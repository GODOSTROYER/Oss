"""Compare the two V2 encoders with one executor, then repeat with the same codec."""

import argparse
import asyncio
import importlib.util
import inspect
import json
import sys
from pathlib import Path

import numpy as np
import zarr

from responsiveness import ArrayConfig, ArraySpec, Int32, V2Codec, cpu, timed, validate


def load_encoder(root):
    path = root / "src/zarr/codecs/_v2.py"
    spec = importlib.util.spec_from_file_location("candidate_v2_codec", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if module.V2Codec.encode is not V2Codec.encode:
        raise ValueError("Expected one shared encode implementation")
    for method in ("_encode_single", "_encode_sync"):
        old = inspect.getsource(getattr(V2Codec, method))
        new = inspect.getsource(getattr(module.V2Codec, method))
        if old != new:
            raise ValueError(f"Changed source for {method}")
    return module.V2Codec(filters=None, compressor=None)


async def run(original, candidate, rounds):
    shape = (511, 513)
    spec = ArraySpec(
        shape=shape,
        dtype=Int32(),
        fill_value=0,
        config=ArrayConfig(order="F", write_empty_chunks=False),
        prototype=cpu.buffer_prototype,
    )
    inputs = np.arange(32 * np.prod(shape), dtype="i4").reshape(32, *shape)
    chunks = [(cpu.NDBuffer(arr), spec) for arr in inputs]
    expected = [
        cpu.Buffer.from_bytes(arr.tobytes(order="F")).as_numpy_array() for arr in inputs
    ]

    async def sample(codec):
        async def encode():
            return [await codec.encode(chunks) for _ in range(4)]

        results, metrics = await timed(encode)
        validate(results, expected)
        return dict(
            zip(
                ("wall_us", "cpu_us", "max_gap_us"),
                (n / 1000 for n in metrics),
                strict=True,
            )
        )

    for codec in (original, candidate):
        await sample(codec)

    series = {"comparison": [], "same_codec": []}
    for index in range(rounds):
        order = ("after", "base") if index % 2 else ("base", "after")
        # Alternate both the control position and the order within each pair.
        for label in reversed(series) if (index // 2) % 2 else series:
            other = original if label == "same_codec" else candidate
            pair = {}
            for side in order:
                pair[side] = await sample(original if side == "base" else other)
            series[label].append(pair)
    return series


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rounds", type=int, default=12)
    args = parser.parse_args()
    if args.rounds < 4 or args.rounds % 4 != 0:
        parser.error("Supply a positive multiple of four")
    if not Path(zarr.__file__).samefile(args.base / "src/zarr/__init__.py"):
        parser.error("Set PYTHONPATH to the original src directory")
    if (args.after / "src/zarr/codecs/_v2.py").samefile(
        args.base / "src/zarr/codecs/_v2.py"
    ):
        parser.error("Use distinct checkouts")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from paired import summarize

    candidate = load_encoder(args.after)
    original = V2Codec(filters=None, compressor=None)
    with zarr.config.set({"async.concurrency": 10}):
        series = asyncio.run(run(original, candidate, args.rounds))
    report = {}
    for name, rows in series.items():
        report[name] = {"rows": rows, "summary": summarize(rows)}
        for metric, summary in report[name]["summary"].items():
            print(
                name,
                metric,
                "paired median",
                summary["ratio"],
                "higher",
                summary["higher"],
            )
    with args.output.open("x") as output:
        json.dump(report, output, indent=2)
        output.write("\n")


if __name__ == "__main__":
    main()
