"""Measure three V2Codec implementations in the same event loop and worker pool."""

import argparse
import asyncio
import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from itertools import permutations
from pathlib import Path
from statistics import median
from time import perf_counter_ns, process_time_ns

# Path, side lengths, storage order, chunks per call, calls, async concurrency.
WORKLOADS = {
    "single": ("codec", (32, 32), "C", 1, 32, 10),
    "small-C": ("codec", (32, 32), "C", 64, 1, 10),
    "repeated-F": ("codec", (511, 513), "F", 32, 4, 10),
    "cap-one": ("codec", (32, 32), "C", 256, 1, 1),
    "batched": ("batched", (32, 32), "C", 32, 1, 10),
    "fused": ("fused", (32, 32), "C", 128, 1, 10),
}
HASHES = {
    "base": "ff555d85bbabcd1f9902a52153dd526bbe1c188d55f709e9656286c694b41202",
    "inline": "3cd695cc40eeac1cc0f5567e6f3a1064ade25b6fa0ab0100cc7f61d359b9f7c1",
    "cooperative": "d5f407a98ead4655d2cf8c2f3716f5b5c9e9fabfaaf7fa8e797f5de38e0c8f66",
}
ORDERS = list(permutations(HASHES)) * 2
HEADER = ["case", "round", "version", "cpu_ns", "wall_ns"]


def load(name, tree):
    path = tree / "src/zarr/codecs/_v2.py"
    if sha256(path.read_bytes()).hexdigest() != HASHES[name]:
        raise ValueError(f"Wrong codec source for {name}")
    spec = spec_from_file_location(f"zarr.codecs._v2_{name}", path)
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.V2Codec(filters=None, compressor=None)


async def collect(trees, file):
    sys.path.insert(0, str(trees[0].resolve() / "src"))
    import numpy as np
    import zarr
    from zarr.core.array_spec import ArrayConfig, ArraySpec
    from zarr.core.buffer import cpu
    from zarr.core.codec_pipeline import BatchedCodecPipeline, FusedCodecPipeline
    from zarr.core.dtype import Int32

    if not Path(zarr.__file__).samefile(trees[0] / "src/zarr/__init__.py"):
        raise ValueError("Use the source checkout for the shared pipeline")
    asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(max_workers=1))
    codecs = {name: load(name, tree) for name, tree in zip(HASHES, trees, strict=True)}
    decoders = {
        "codec": codecs,
        "batched": {
            key: BatchedCodecPipeline.from_codecs((codec,), batch_size=1)
            for key, codec in codecs.items()
        },
        "fused": {key: FusedCodecPipeline.from_codecs((codec,)) for key, codec in codecs.items()},
    }

    async def workload(label, out):
        path, shape, order, chunks, repetitions, concurrency = WORKLOADS[label]
        values = np.arange(chunks * np.prod(shape), dtype="i4").reshape(chunks, *shape)
        spec = ArraySpec(
            shape=shape,
            dtype=Int32(),
            fill_value=0,
            config=ArrayConfig(order=order, write_empty_chunks=False),
            prototype=cpu.buffer_prototype,
        )
        inputs = [(cpu.Buffer.from_bytes(v.tobytes(order=order)), spec) for v in values]

        async def measure(decode):
            before = process_time_ns()
            start = perf_counter_ns()
            batches = [await decode(inputs) for _ in range(repetitions)]
            wall = perf_counter_ns() - start
            elapsed = process_time_ns() - before
            for batch in batches:
                for (source, _), result, reference in zip(inputs, batch, values, strict=True):
                    view = result.as_numpy_array()
                    if not np.shares_memory(view, source.as_numpy_array()):
                        raise ValueError("Lost zero-copy view")
                    if view.dtype != reference.dtype or not np.array_equal(view, reference):
                        raise ValueError("Wrong decoded result")
            return elapsed, wall

        with zarr.config.set({"async.concurrency": concurrency}):
            for key in HASHES:
                await measure(decoders[path][key].decode)
            for round_id, sequence in enumerate(ORDERS, 1):
                for key in sequence:
                    cpu_elapsed, wall = await measure(decoders[path][key].decode)
                    out.writerow([label, round_id, key, cpu_elapsed, wall])

    with file.open("x", newline="") as dst:
        out = csv.writer(dst, lineterminator="\n")
        out.writerow(HEADER)
        for label in WORKLOADS:
            await workload(label, out)
            dst.flush()


def report(file):
    print(
        "case metric base_us inline_us cooperative_us cooperative/base faster/12 cooperative/inline"
    )
    with file.open(newline="") as src:
        rows = csv.reader(src)
        if next(rows, None) != HEADER:
            raise ValueError("Wrong timing columns")
        for case in WORKLOADS:
            values = {key: [] for key in HASHES}
            for index, order in enumerate(ORDERS, 1):
                for name in order:
                    row = next(rows, [])
                    if len(row) != 5 or row[:3] != [case, str(index), name]:
                        raise ValueError(f"Missing or misplaced result for {case} {index} {name}")
                    times = tuple(int(x) for x in row[3:])
                    if min(times) <= 0:
                        raise ValueError("Nonpositive time")
                    values[name].append(times)
            for i, metric in enumerate(("cpu", "wall")):
                base, inline, cooperative = [
                    [sample[i] / 1000 for sample in runs] for runs in values.values()
                ]
                ratios = [a / b for a, b in zip(cooperative, base, strict=True)]
                overhead = [a / b for a, b in zip(cooperative, inline, strict=True)]
                print(
                    case,
                    metric,
                    f"{median(base):.1f} {median(inline):.1f} {median(cooperative):.1f}",
                    f"{median(ratios):.3f} {sum(r < 1 for r in ratios)} {median(overhead):.3f}",
                )
        if next(rows, None) is not None:
            raise ValueError("Extra timing rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", nargs=3, type=Path, metavar=("BASE", "INLINE", "COOPERATIVE"))
    parser.add_argument("--file", type=Path, default=Path(__file__).with_name("timings.csv"))
    args = parser.parse_args()
    if args.collect:
        asyncio.run(collect(args.collect, args.file))
    report(args.file)
