"""Check the two paired warm-cache comparisons and summarize per-call CPU costs."""

from __future__ import annotations

import csv
import hashlib
import itertools
import math
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
SCENARIOS = {10: 0, 100: 128, 500: 512}
METHODS = ("raw-key", "compressed-key", "inflate-json")


def compare(name, side, digest):
    original = (ROOT.parent / "model-refresh" / "records" / f"pr-{side}.csv").read_bytes()
    if hashlib.sha256(original).hexdigest() != digest:
        raise ValueError("Unexpected baseline observations")
    expected = original.replace(b",first.py\n", b",moved.py\n")
    if original.count(b",first.py\n") != 8 or (ROOT / f"{name}.csv").read_bytes() != expected:
        raise ValueError(f"{name}: expected exactly the eight warm file locations to change")
    print(f"{name}: 16 cases, 8 warm file locations corrected, all other cells unchanged")


def costs(name):
    samples = {}
    sizes = {}
    with (ROOT / name).open(newline="") as source:
        rows = csv.reader(source, strict=True)
        if next(rows) != [
            "tasks",
            "random_bytes_per_task",
            "raw_bytes",
            "compressed_bytes",
            "round",
            "method",
            "runs",
            "cpu_us",
        ]:
            raise ValueError("Unexpected timing header")
        for line, row in enumerate(rows, 2):
            count, extra, raw, packed, trial = map(int, row[:5])
            method, runs, cpu = row[5:]
            key = count, trial, method
            if SCENARIOS.get(count) != extra or key in samples:
                raise ValueError(f"Unexpected or duplicate timing on line {line}")
            if not 0 < packed < raw or sizes.setdefault(count, (raw, packed)) != (raw, packed):
                raise ValueError(f"Inconsistent payload sizes on line {line}")
            expected_runs = {
                "raw-key": 5000,
                "compressed-key": min(5000, max(5, 8_000_000 // packed)),
                "inflate-json": max(3, 2_000_000 // raw),
            }
            if (
                not math.isfinite(float(cpu))
                or float(cpu) <= 0
                or int(runs) != expected_runs.get(method)
            ):
                raise ValueError(f"Invalid timing on line {line}")
            samples[key] = float(cpu)
    if samples.keys() != set(itertools.product(SCENARIOS, range(1, 8), METHODS)):
        raise ValueError("Expected 63 timings")
    print(name)
    print("tasks raw_bytes compressed_bytes median_cpu_us_raw_key compressed_key inflate_json")
    for count in SCENARIOS:
        values = [
            median(samples[count, trial, method] for trial in range(1, 8)) for method in METHODS
        ]
        print(count, *sizes[count], *values)


if __name__ == "__main__":
    compare("warm", "before", "b9c628c139492ff9a4d7a4c7b191f8cb149829e5b03079f6de5a3cb0a05c56fa")
    compare("both", "after", "628a177588b90744780f3835bb304d3d71c04b4c5c2d7159757ef3454fcb19cb")
    for name in ("cost.csv", "cost-repeat.csv"):
        costs(name)
