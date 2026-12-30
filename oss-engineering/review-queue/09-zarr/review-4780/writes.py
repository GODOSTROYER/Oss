"""Check queued cancellation of fused writes and the PR's actual 1 MiB cutoff."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from threading import get_ident
from unittest.mock import patch

import numpy as np
from zarr.codecs import _v2
from zarr.codecs._v2 import V2Codec
from zarr.core.array_spec import ArrayConfig, ArraySpec
from zarr.core.buffer import cpu
from zarr.core.codec_pipeline import FusedCodecPipeline
from zarr.core.dtype import UInt8

if not __debug__:
    raise RuntimeError("Run with assertions enabled")
if len(sys.argv) != 3 or sys.argv[2] not in {"inline", "cooperative"}:
    raise SystemExit("usage: python writes.py RESULTS_DIR {inline|cooperative}")
variant = sys.argv[2]
source = Path(sys.argv[1], variant, "src", "zarr", "codecs", "_v2.py")
assert Path(_v2.__file__).samefile(source)
assert _v2._INLINE_ENCODE_MAX_BYTES == 1 << 20


def spec(shape, order):
    return ArraySpec(
        shape=shape,
        dtype=UInt8(),
        fill_value=0,
        config=ArrayConfig(order=order, write_empty_chunks=False),
        prototype=cpu.buffer_prototype,
    )


async def check_writes(order, filters, count):
    codec = V2Codec(filters=filters, compressor=None)
    pipeline = FusedCodecPipeline.from_codecs((codec,))
    values = np.arange(count * 6, dtype="u1").reshape(count, 2, 3)
    chunk_spec = spec((2, 3), order)
    chunks = [
        (cpu.NDBuffer.from_numpy_array(value) if i % 5 else None, chunk_spec)
        for i, value in enumerate(values)
    ]
    loop, thread = asyncio.get_running_loop(), get_ident()
    encode = V2Codec._encode_sync
    callbacks = []
    finished = 0

    def cancel():
        callbacks.append((finished, task.cancel()))

    def traced(*args):
        nonlocal finished
        assert get_ident() == thread
        encoded = encode(*args)
        finished += 1
        if finished == 1:
            loop.call_soon(cancel)
        return encoded

    with patch.object(V2Codec, "_encode_sync", traced):
        task = asyncio.create_task(pipeline.encode(chunks))
        try:
            await task
        except asyncio.CancelledError:
            cancelled = True
        else:
            cancelled = False
        await asyncio.sleep(0)

    expected = (
        1 if variant == "cooperative" else sum(chunk is not None for chunk, _ in chunks)
    )
    assert callbacks == [(expected, variant == "cooperative")]
    assert (finished, cancelled) == callbacks[0]
    result = await pipeline.encode(chunks)
    for (chunk, _), actual, value in zip(chunks, result, values, strict=True):
        if chunk is None:
            assert actual is None
        else:
            assert actual.to_bytes() == value.tobytes(order=order)
    print(
        variant,
        order,
        "none" if filters is None else "empty",
        count,
        finished,
        cancelled,
    )


async def check_boundary(shape, order):
    codec = V2Codec(filters=None, compressor=None)
    array = np.arange(np.prod(shape), dtype="u1").reshape(shape, order=order)
    chunk_spec = spec(shape, order)
    source = cpu.NDBuffer.from_numpy_array(array)
    with patch.object(asyncio, "to_thread", wraps=asyncio.to_thread) as worker:
        encoded = await codec._encode_single(source, chunk_spec)
        assert encoded.to_bytes() == array.tobytes(order=order)
        writes = worker.await_count
        decoded = await codec._decode_single(encoded, chunk_spec)
        reads = worker.await_count - writes
    assert (writes, reads) == (int(array.nbytes > 1 << 20), 0)
    np.testing.assert_array_equal(decoded.as_numpy_array(), array, strict=True)
    assert np.shares_memory(decoded.as_numpy_array(), encoded.as_numpy_array())
    print(variant, order, array.nbytes, writes, reads)


async def main():
    print("variant order filters slots encoded_before_callback cancelled")
    for order in ("C", "F"):
        for filters in (None, ()):
            for count in (37, 128):
                await check_writes(order, filters, count)
    print("variant order bytes encode_workers decode_workers")
    for order in ("C", "F"):
        # 1 MiB minus one byte, exactly 1 MiB, then one byte above.
        for shape in ((3, 349525), (1024, 1024), (17, 61681)):
            await check_boundary(shape, order)


asyncio.run(main())
