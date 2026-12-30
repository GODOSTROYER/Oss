"""Schedule cancellation on the first completed view in three public decode paths."""

import asyncio
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

VERSIONS = ("base", "inline", "cooperative")


async def check(tree: Path, version: str) -> None:
    src = tree.resolve() / "src"
    sys.path.insert(0, str(src))
    import numpy as np
    import zarr
    from zarr.codecs._v2 import V2Codec
    from zarr.core.array_spec import ArrayConfig, ArraySpec
    from zarr.core.buffer import cpu
    from zarr.core.codec_pipeline import BatchedCodecPipeline, FusedCodecPipeline
    from zarr.core.dtype import parse_dtype

    assert Path(zarr.__file__).samefile(src / "zarr/__init__.py")
    codec = V2Codec(filters=None, compressor=None)
    array = np.arange(256, dtype="<i4")
    item = (
        cpu.Buffer.from_bytes(array.tobytes()),
        ArraySpec(
            shape=array.shape,
            dtype=parse_dtype(array.dtype, zarr_format=2),
            fill_value=None,
            config=ArrayConfig(order="C", write_empty_chunks=False),
            prototype=cpu.buffer_prototype,
        ),
    )
    loop = asyncio.get_running_loop()
    original = V2Codec._decode_sync
    paths = {
        "codec": codec,
        "batched": BatchedCodecPipeline.from_codecs((codec,), batch_size=1),
        "fused": FusedCodecPipeline.from_codecs((codec,)),
    }

    async def run(name, pipeline, length):
        callbacks = []
        finished = 0

        def cancel():
            callbacks.append((finished, pending.cancel()))

        def traced(*args):
            nonlocal finished
            result = original(*args)
            finished += 1
            if finished == 1:
                loop.call_soon_threadsafe(cancel)
            return result

        with patch.object(V2Codec, "_decode_sync", traced):
            pending = asyncio.create_task(pipeline.decode([item] * length))
            try:
                values = await pending
            except asyncio.CancelledError:
                cancelled = True
            else:
                cancelled = False
                assert len(values) == length
                np.testing.assert_array_equal(values[-1].as_numpy_array(), array, strict=True)
        # A completed fused batch may leave the callback queued for the next turn.
        await asyncio.sleep(0)
        expected = length if version == "inline" and name != "batched" else 1
        should_cancel = version != "inline" or name != "fused"
        assert callbacks == [(expected, should_cancel)], (version, name, length, callbacks)
        assert cancelled == should_cancel and finished == expected
        (actual,) = await pipeline.decode([item])
        np.testing.assert_array_equal(actual.as_numpy_array(), array, strict=True)
        print(version, name, length, finished, "cancelled" if cancelled else "completed")

    with zarr.config.set({"async.concurrency": 1}):
        for name, pipeline in paths.items():
            for length in (1, 8, 128, 4096):
                await run(name, pipeline, length)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    if sys.argv[1:2] == ["--check"]:
        asyncio.run(check(Path(sys.argv[2]), sys.argv[3]))
    elif len(sys.argv) == 4:
        print("variant path batch decoded outcome", flush=True)
        for path, name in zip(sys.argv[1:], VERSIONS, strict=True):
            subprocess.run([sys.executable, "-IB", __file__, "--check", path, name], check=True)
    else:
        raise SystemExit("usage: cancellation.py BASE INLINE COOPERATIVE")
