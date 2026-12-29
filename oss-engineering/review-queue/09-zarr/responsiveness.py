"""Direct V2Codec batches on a local asyncio loop, with no store or pipeline.

Select the checkout with PYTHONPATH=/path/to/checkout/src. The default output
is suitable for paired.py. Values are medians of trial wall time, process CPU
time and longest observed timer gap, in microseconds per entire workload.
Use --counts separately to record actual executor submissions, including zero.

The timer requests a callback every 0.5 ms. Include both endpoints so even a
fully blocked loop produces a sample. Short runs can have gap == wall time.
Timer granularity, the GIL and OS scheduling all affect the observed gaps.
"""

import argparse
import asyncio
import json
from statistics import median
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

import numcodecs
import numpy as np
import zarr
from zarr.codecs._v2 import V2Codec
from zarr.core.array_spec import ArrayConfig, ArraySpec
from zarr.core.buffer import cpu
from zarr.core.dtype.npy.int import Int32


def cases():
    # Each input is a distinct C-contiguous int32 chunk. F writes copy it.
    # 511 * 513 * 4 is one int32 below the 1 MiB boundary.
    raw = V2Codec(filters=None, compressor=None)
    yield "small-C", raw, (32, 32), "C", 64, 1
    for order in "CF":
        yield f"below-{order}", raw, (511, 513), order, 10, 1
        yield f"exact-{order}", raw, (512, 512), order, 10, 1
    zstd = V2Codec(filters=None, compressor=numcodecs.Zstd(level=1))
    shuffle = V2Codec(filters=(numcodecs.Shuffle(elementsize=4),), compressor=None)
    yield "zstd-C", zstd, (32, 32), "C", 64, 1
    yield "shuffle-C", shuffle, (32, 32), "C", 64, 1
    # Reuse the same 32 inputs in four back-to-back calls without extra yields.
    yield "repeated-F", raw, (511, 513), "F", 32, 4
    yield "large-F", raw, (4096, 4096), "F", 1, 1


def reference(data, codec, order):
    """Construct wire bytes independently of Zarr's V2Codec."""
    if codec.compressor is not None:
        return codec.compressor.encode(data)
    if codec.filters:
        return bytes(codec.filters[0].encode(data))
    return data.tobytes(order=order)


def validate(results, expected):
    for batch in results:
        for actual, wanted in zip(batch, expected, strict=True):
            data = actual.as_numpy_array()
            if data.dtype != wanted.dtype or not np.array_equal(data, wanted):
                raise AssertionError("Unexpected codec output")


async def timed(run):
    loop = asyncio.get_running_loop()
    longest = 0

    def beat():
        nonlocal last, longest, handle
        now = perf_counter_ns()
        longest = max(longest, now - last)
        last = now
        handle = loop.call_later(0.0005, beat)

    handle = loop.call_later(0.0005, beat)
    cpu_start = process_time_ns()
    last = start = perf_counter_ns()
    try:
        results = await run()
        end = perf_counter_ns()
        cpu_elapsed = process_time_ns() - cpu_start
    finally:
        handle.cancel()
    return results, (end - start, cpu_elapsed, max(longest, end - last))


async def measure(name, operation, inputs, expected, batches, args):
    async def run():
        return [await operation(inputs) for _ in range(batches)]

    if args.counts:
        loop = asyncio.get_running_loop()
        with patch.object(
            loop, "run_in_executor", wraps=loop.run_in_executor
        ) as submit:
            results = await run()
        validate(results, expected)
        return {"chunks": len(inputs) * batches, "submissions": submit.call_count}

    validate(await run(), expected)  # warm up this workload
    samples = []
    for _ in range(args.samples):
        results, values = await timed(run)
        validate(results, expected)
        del results
        samples.append(values)
    for metric, values in zip(("wall", "cpu", "max-gap"), zip(*samples), strict=True):
        print(f"{name}-{metric}-us", median(values) / 1000)


async def main(args):
    counts = {}
    for name, codec, shape, order, slots, batches in cases():
        if args.write_control and name != "repeated-F":
            continue
        spec = ArraySpec(
            shape=shape,
            dtype=Int32(),
            fill_value=0,
            config=ArrayConfig(order=order, write_empty_chunks=False),
            prototype=cpu.buffer_prototype,
        )
        values = np.arange(slots * np.prod(shape), dtype="i4").reshape(slots, *shape)
        chunks = [(cpu.NDBuffer(data), spec) for data in values]
        encoded = [
            (cpu.Buffer.from_bytes(reference(data, codec, order)), spec)
            for data in values
        ]
        wire = [chunk.as_numpy_array() for chunk, _ in encoded]
        counts[name + "-write"] = await measure(
            name + "-write", codec.encode, chunks, wire, batches, args
        )
        if args.write_control:
            continue
        counts[name + "-read"] = await measure(
            name + "-read", codec.decode, encoded, values, batches, args
        )

    if args.counts:
        print(json.dumps({"source": zarr.__file__, "cases": counts}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--counts", action="store_true", help="count submissions without timing"
    )
    parser.add_argument(
        "--samples", type=int, default=3, help="timed trials after warmup"
    )
    parser.add_argument(
        "--write-control",
        action="store_true",
        help="run only the repeated F-order writes with no preceding decode",
    )
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be positive")
    with zarr.config.set({"async.concurrency": 10}):
        asyncio.run(main(args))
