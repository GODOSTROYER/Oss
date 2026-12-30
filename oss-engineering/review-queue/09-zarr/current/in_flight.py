"""Check queued cancellation while several raw views may be in flight."""

import asyncio
import sys
from pathlib import Path
from threading import get_ident
from unittest.mock import patch

import numpy as np
import zarr
from zarr.codecs._v2 import V2Codec
from zarr.core.array_spec import ArrayConfig, ArraySpec
from zarr.core.buffer import cpu
from zarr.core.codec_pipeline import BatchedCodecPipeline, FusedCodecPipeline
from zarr.core.dtype import Int32

if not __debug__:
    raise RuntimeError("Run with assertions enabled")
if len(sys.argv) != 3 or sys.argv[2] not in {"inline", "cooperative"}:
    raise SystemExit(
        "usage: PYTHONPATH=RESULTS_DIR/VARIANT/src python -B in_flight.py RESULTS_DIR VARIANT"
    )

version = sys.argv[2]
source = Path(sys.argv[1], version, "src").resolve()
assert Path(zarr.__file__).samefile(source / "zarr/__init__.py")
codec = V2Codec(filters=None, compressor=None)
batch_size = 7
spec = ArraySpec(
    shape=(2, 3),
    dtype=Int32(),
    fill_value=0,
    config=ArrayConfig(order="F", write_empty_chunks=False),
    prototype=cpu.buffer_prototype,
)
pipelines = {
    "codec": codec,
    "batched": BatchedCodecPipeline.from_codecs((codec,), batch_size=batch_size),
    "fused": FusedCodecPipeline.from_codecs((codec,)),
}


async def check(path, pipeline, count, limit):
    values = np.arange(count * 6, dtype="i4").reshape(count, 2, 3)
    inputs = [
        (cpu.Buffer.from_bytes(value.tobytes(order="F")) if i % 5 else None, spec)
        for i, value in enumerate(values)
    ]
    # Only real chunks reach _decode_sync. The batched path starts one group at a time.
    group = inputs[:batch_size] if path == "batched" else inputs
    eligible = sum(chunk is not None for chunk, _ in group)
    loop = asyncio.get_running_loop()
    thread = get_ident()
    original = V2Codec._decode_sync
    finished = 0
    callbacks = []

    def cancel():
        callbacks.append((finished, task.cancel()))

    def traced(*args):
        nonlocal finished
        assert get_ident() == thread
        view = original(*args)
        finished += 1
        if finished == 1:
            loop.call_soon(cancel)
        return view

    with patch.object(V2Codec, "_decode_sync", traced):
        task = asyncio.create_task(pipeline.decode(inputs))
        try:
            await task
        except asyncio.CancelledError:
            cancelled = True
        else:
            cancelled = False
        # Run callbacks queued by an already-complete fused call.
        await asyncio.sleep(0)

    expected = eligible
    if version == "cooperative":
        expected = 1 if path == "fused" else min(eligible, limit)
    should_cancel = version == "cooperative" or path != "fused"
    assert callbacks == [(expected, should_cancel)], (path, count, limit, callbacks)
    assert (finished, cancelled) == (expected, should_cancel), (finished, cancelled)

    # Replay the whole sparse batch immediately and verify order, aliasing and values.
    output = await pipeline.decode(inputs)
    for (chunk, _), actual, value in zip(inputs, output, values, strict=True):
        if chunk is None:
            assert actual is None
        else:
            view = actual.as_numpy_array()
            np.testing.assert_array_equal(view, value, strict=True)
            assert np.shares_memory(view, chunk.as_numpy_array())
    print(
        version, path, count, limit, finished, "cancelled" if cancelled else "completed"
    )


async def main():
    for limit in (2, 4, 8):
        with zarr.config.set({"async.concurrency": limit}):
            for path, pipeline in pipelines.items():
                for count in (37, 128):
                    await check(path, pipeline, count, limit)


asyncio.run(main())
