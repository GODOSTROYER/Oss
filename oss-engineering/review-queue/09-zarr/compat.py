"""Compare two Zarr source trees using real v2 LocalStore writes and reads.

Run python compat.py CLEAN_CHECKOUT PATCHED_CHECKOUT in the same environment
used for the tests. Both trees need src/zarr/_version.py.
"""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numcodecs
import numpy as np

# src/zarr/codecs/_v2.py at ce634dd07bef1a4d6dd529e52e666c3eeed0974e
BASE_SHA256 = "ff555d85bbabcd1f9902a52153dd526bbe1c188d55f709e9656286c694b41202"


def cases():
    yield "scalar", np.array(77, dtype="i4"), (), None, None
    yield "vector", np.arange(67, dtype="u1")[::-1], (16,), None, None
    yield "empty", np.empty((0, 6), dtype="<f4"), (2, 3), None, None
    view = np.arange(410, dtype=">i2").reshape(10, 41)[::-1, 1::3]
    yield "strided", view, (4, 6), None, None
    floats = np.arange(77, dtype="<f8").reshape((11, 7), order="F")
    floats[0, :4] = [np.nan, -0.0, np.inf, -np.inf]
    yield "float", floats, (5, 4), None, None
    cube = (np.arange(75) + 0.25j).astype(">c8").reshape(3, 5, 5)
    yield "cube", cube, (2, 3, 4), None, None
    # 1 MiB minus one int32, exactly 1 MiB, plus one int32, and over 2 MiB.
    for name, shape in [
        ("below", (511, 513)),
        ("exact", (512, 512)),
        ("above", (5, 52429)),
        ("large", (1024, 513)),
    ]:
        data = np.arange(np.prod(shape), dtype="<i4").reshape(shape)
        yield name, data, shape, None, None
    data = np.arange(117, dtype="<i4").reshape(9, 13)
    yield "zstd", data, (4, 7), numcodecs.Zstd(level=1), None
    yield "shuffle", data, (4, 7), None, [numcodecs.Shuffle(elementsize=4)]
    yield "delta-blosc", data, (4, 7), numcodecs.Blosc(), [numcodecs.Delta(dtype="<i4")]


def check_raw(path, data, chunks, order):
    """Independent NumPy oracle for v2 chunk keys, padding and byte order."""
    grid = tuple((n + c - 1) // c for n, c in zip(data.shape, chunks, strict=True))
    for index in np.ndindex(grid):
        key = ".".join(map(str, index)) or "0"
        slices = tuple(
            slice(i * c, (i + 1) * c) for i, c in zip(index, chunks, strict=True)
        )
        part = data[slices]
        if not np.any(part):
            assert not (path / key).exists(), (path, key)
            continue
        padded = np.zeros(chunks, dtype=data.dtype)
        padded[tuple(slice(n) for n in part.shape)] = part
        assert (path / key).read_bytes() == padded.tobytes(order=order), (path, key)


def short_reads(array, path):
    """Remove a byte or a complete element, then verify successful recovery."""
    chunk = path / "0.0"
    original = chunk.read_bytes()
    errors = []
    for cut in (1, array.dtype.itemsize):
        chunk.write_bytes(original[:-cut])
        try:
            array[...]
        except ValueError as error:
            errors.append((cut, type(error).__name__, str(error)))
        else:
            raise AssertionError(f"{path} accepted a chunk short by {cut} bytes")
        finally:
            chunk.write_bytes(original)
    return errors


def exercise(tree, output):
    source = tree / "src"
    sys.path.insert(0, str(source))
    import zarr
    from zarr.codecs import _v2

    assert Path(zarr.__file__).samefile(source / "zarr/__init__.py")
    assert Path(_v2.__file__).samefile(source / "zarr/codecs/_v2.py")
    output.mkdir()
    errors = {}
    for order in ("C", "F"):
        for name, data, chunks, compressor, filters in cases():
            path = output / f"{name}-{order}"
            array = zarr.create_array(
                path,
                shape=data.shape,
                chunks=chunks,
                dtype=data.dtype,
                order=order,
                zarr_format=2,
                compressors=compressor,
                filters=filters,
                fill_value=0,
                config={"write_empty_chunks": False},
            )
            array[...] = data
            np.testing.assert_array_equal(
                array[...], data, strict=True, err_msg=path.name
            )
            if name == "strided":
                # Partial overwrite across chunks, then clear one complete chunk.
                check_raw(path, data, chunks, order)
                expected = data.copy()
                array[1:9, 2:11] = expected[1:9, 2:11] = data[8:0:-1, 10:1:-1]
                array[4:8, 6:12] = expected[4:8, 6:12] = 0
                data = expected
            if compressor is None and filters is None:
                check_raw(path, data, chunks, order)
            reader = zarr.open_array(path, mode="r", zarr_format=2)
            if name in ("exact", "large"):
                errors[path.name] = short_reads(reader, path)
                np.testing.assert_array_equal(
                    reader[-2:, -3:], data[-2:, -3:], strict=True
                )
            np.testing.assert_array_equal(
                reader[...], data, strict=True, err_msg=path.name
            )
    (output / "errors.json").write_text(json.dumps(errors, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    trees = [args.base.resolve(), args.after.resolve()]
    codecs = [tree / "src/zarr/codecs/_v2.py" for tree in trees]
    if hashlib.sha256(codecs[0].read_bytes()).hexdigest() != BASE_SHA256:
        parser.error("expected the clean V2Codec from ce634dd07bef")
    if (
        codecs[0].samefile(codecs[1])
        or codecs[0].read_bytes() == codecs[1].read_bytes()
    ):
        parser.error("pass a distinct patched checkout")
    with TemporaryDirectory() as temp:
        base, after = Path(temp) / "base", Path(temp) / "after"
        for tree, output in zip(trees, (base, after), strict=True):
            subprocess.run(
                [sys.executable, "-I", "-B", __file__, "--exercise", tree, output],
                check=True,
                timeout=120,
            )
        files = {file.relative_to(base) for file in base.rglob("*") if file.is_file()}
        other = {file.relative_to(after) for file in after.rglob("*") if file.is_file()}
        if files != other:
            raise AssertionError(f"Differing store keys: {files ^ other}")
        for key in sorted(files):
            if (base / key).read_bytes() != (after / key).read_bytes():
                raise AssertionError(f"Different contents for {key}")
        errors = json.loads((base / "errors.json").read_text())
        print(
            f"{len(list(base.glob('*/.zarray')))} v2 arrays matched NumPy, "
            f"{sum(key.name[0].isdigit() for key in files)} chunks and all metadata "
            f"matched byte-for-byte, {sum(map(len, errors.values()))} short-read errors matched"
        )


if __name__ == "__main__":
    if sys.argv[1:2] == ["--exercise"]:
        exercise(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        main()
