"""Verify raw format 2 decode dispatch, data sharing and fallback behavior.

Run python views.py CLEAN_CHECKOUT PATCHED_CHECKOUT with the test dependencies.
Both source trees need their generated src/zarr/_version.py. Each checkout runs
in a separate interpreter. No timing thresholds or external services are used.
"""

import argparse
import asyncio
import subprocess
import sys
from pathlib import Path
from threading import get_ident
from unittest.mock import patch

import numcodecs
import numpy as np


async def check(tree, version):
    source = tree.resolve() / "src"
    sys.path.insert(0, str(source))
    import zarr
    from zarr.codecs import _v2
    from zarr.core.array_spec import ArrayConfig, ArraySpec
    from zarr.core.buffer import cpu
    from zarr.core.dtype import parse_dtype

    assert Path(zarr.__file__).samefile(source / "zarr/__init__.py")
    assert Path(_v2.__file__).samefile(source / "zarr/codecs/_v2.py")
    loop = asyncio.get_running_loop()
    loop_thread = get_ident()
    codec = _v2.V2Codec(filters=None, compressor=None)
    baseline = version == "base"

    def spec_for(dtype, order):
        return ArraySpec(
            shape=(3, 4),
            dtype=parse_dtype(dtype, zarr_format=2),
            fill_value=None,
            config=ArrayConfig(order=order, write_empty_chunks=False),
            prototype=cpu.buffer_prototype,
        )

    class Identity(numcodecs.abc.Codec):
        codec_id = "test_identity"

        def encode(self, data):
            assert get_ident() != loop_thread
            return data

        def decode(self, data, out=None):
            assert get_ident() != loop_thread
            return data

    # Explicitly enumerate expected types independently of the implementation.
    kinds = [
        "bool",
        "i1",
        "u1",
        "i2",
        "u2",
        "i4",
        "u4",
        "i8",
        "u8",
        "f2",
        "f4",
        "f8",
        "c8",
        "c16",
        "m8[ms]",
        "M8[s]",
    ]
    classes = set()
    cases = 0
    with patch.object(loop, "run_in_executor", wraps=loop.run_in_executor) as submit:
        for code in kinds:
            for byteorder in "<>" if np.dtype(code).itemsize > 1 else "|":
                dtype = np.dtype(code).newbyteorder(byteorder)
                for order in "CF":
                    spec = spec_for(dtype, order)
                    classes.add(type(spec.dtype))
                    values = (np.arange(12) % 5).reshape(3, 4).astype(dtype)
                    src = cpu.Buffer.from_bytes(values.tobytes(order=order))
                    actual, missing = await codec.decode(((src, spec), (None, spec)))
                    assert missing is None
                    dest = actual.as_numpy_array()
                    np.testing.assert_array_equal(dest, values, strict=True)
                    assert np.shares_memory(dest, src.as_numpy_array())
                    assert not dest.flags.writeable
                    cases += 1
        assert cases == 58 and len(classes) == 16
        assert submit.call_count == (cases if baseline else 0)
        print(
            f"{version} verified {cases} read-only views across {len(classes)} dtypes, "
            f"C/F layouts, byte orders and missing chunks. Submissions = {submit.call_count}"
        )

        submit.reset_mock()
        for code in ("S4", "U2", "V4", [("x", "i2"), ("y", "u2")]):
            dtype = np.dtype(code)
            spec = spec_for(dtype, "C")
            values = np.zeros(spec.shape, dtype=dtype)
            src = cpu.Buffer.from_bytes(values.tobytes())
            (actual,) = await codec.decode(((src, spec),))
            np.testing.assert_array_equal(actual.as_numpy_array(), values, strict=True)
        assert submit.call_count == 4
        print(
            f"{version} offloaded fixed byte strings, Unicode, void and record dtypes."
        )

        submit.reset_mock()
        spec = spec_for(np.dtype("i4"), "C")
        values = np.arange(12, dtype="i4").reshape(spec.shape)
        for custom in (
            _v2.V2Codec(filters=(Identity(),), compressor=None),
            _v2.V2Codec(filters=None, compressor=Identity()),
        ):
            (encoded,) = await custom.encode(((cpu.NDBuffer(values), spec),))
            (actual,) = await custom.decode(((encoded, spec),))
            np.testing.assert_array_equal(actual.as_numpy_array(), values, strict=True)
        assert submit.call_count == 4
        print(
            f"{version} ran the custom filter and compressor on workers in both directions."
        )

        submit.reset_mock()
        for cut in (1, values.itemsize):
            src = cpu.Buffer.from_bytes(values.tobytes()[:-cut])
            try:
                await codec.decode(((src, spec),))
            except ValueError:
                pass
            else:
                raise AssertionError(f"Accepted a chunk short by {cut} bytes")
        assert submit.call_count == (2 if baseline else 0)

        # Queue cancellation before the first per-chunk task can start.
        src = cpu.Buffer.from_bytes(values.tobytes())
        pending = asyncio.create_task(codec.decode(((src, spec),)))
        loop.call_soon(pending.cancel)
        try:
            await pending
        except asyncio.CancelledError:
            pass
        else:
            raise AssertionError("Pending cancellation was lost")
        (actual,) = await codec.decode(((src, spec),))
        np.testing.assert_array_equal(actual.as_numpy_array(), values, strict=True)
        print(
            f"{version} rejected two truncated reads, propagated cancellation and read again."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    for version, tree in (("base", args.base), ("after", args.after)):
        subprocess.run(
            [sys.executable, "-I", "-B", __file__, "--check", version, tree],
            check=True,
            timeout=120,
        )


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"]:
        asyncio.run(check(Path(sys.argv[3]), sys.argv[2]))
    else:
        main()
