"""Check the saved retention results, or collect three new runs per variant."""

import argparse
import csv
import subprocess
from pathlib import Path

BUDGET = 16 * (65_536 + 16)
MIB = 1 << 20
FIRST, SECOND = BUDGET * 3 // 4, BUDGET // 4
# Prefix lengths in bytes (= output ids) and calls per step.
SCENARIOS = {
    "giant": [
        (6 * MIB, 1),
        (6 * MIB, 1),
        (1, 10000),
        (3, 1),
        (6 * MIB, 1),
        (4, 1),
        (4, 1),
    ],
    "fill": [(FIRST, 1), (SECOND, 1), (FIRST, 2), (SECOND, 2)],
    "edge": [(BUDGET, 1), (BUDGET + 1, 1), (BUDGET + 1, 2), (BUDGET, 1)],
    "mixed": [(2 * MIB, 1), (4, 1), (2 * MIB, 1), (4, 1)],
    "shrink": [(2 * MIB, 1), (2 * MIB - 1, 1), (2 * MIB, 1)],
    "normal": [
        (2, 3),
        (3, 3),
        (4, 3),
        (128, 3),
        (32 * 1024, 3),
        (1, 10000),
        (32 * 1024, 1),
    ],
}
VARIANTS = ("main", "cache", "pr", "both")
FIELDS = ["scenario", "step", "bytes", "repeats", "live_delta", "calls", "requested"]


def collect(directory, path):
    with path.open("x", newline="") as dest:
        writer = csv.writer(dest, lineterminator="\n")
        writer.writerow(["run", "variant", *FIELDS])
        for run in range(1, 4):
            for scenario in SCENARIOS:
                for variant in VARIANTS if run % 2 else reversed(VARIANTS):
                    result = subprocess.check_output(
                        [directory / (variant + "-bin"), scenario], text=True
                    )
                    rows = csv.reader(result.splitlines())
                    if next(rows) != FIELDS:
                        raise ValueError(f"bad probe header for {variant}")
                    writer.writerows([run, variant, *row] for row in rows)


def model(steps, patched):
    # Each input is a prefix of a single word. Its length identifies it here.
    # Simulate the shared spill space. Inline ids never touch it.
    words = set()
    used = capacity = 0
    for length, _ in steps:
        request = 0
        if length > 3 and length not in words:
            if used + length > BUDGET:
                words.clear()
                used = 0
                if patched and length <= BUDGET < capacity:
                    capacity = 0
            words.add(length)
            used += length
            if used > capacity:
                capacity = max(used, 2 * capacity)
                if patched:
                    capacity = min(capacity, max(BUDGET, length))
                request = capacity * 4
        yield (capacity * 4, int(request > 0), request)


def check(path):
    expected = {
        (run, variant, name, step): spec
        for run in range(1, 4)
        for variant in VARIANTS
        for name, steps in SCENARIOS.items()
        for step, spec in enumerate(steps)
    }
    samples = {}
    with path.open(newline="") as source:
        reader = csv.reader(source)
        if next(reader) != ["run", "variant", *FIELDS]:
            raise ValueError("bad CSV header")
        for run, variant, name, step, size, repeat, live, calls, requested in reader:
            key = int(run), variant, name, int(step)
            if expected.pop(key, None) != (int(size), int(repeat)):
                raise ValueError(f"unexpected, duplicate or malformed row {key}")
            result = int(live), int(calls), int(requested)
            _, count, total = result
            if count < 0 or total < count or (count == 0 and total > 0):
                raise ValueError(f"invalid allocation counts at {key}")
            if samples.setdefault(key[1:], result) != result:
                raise ValueError(f"inconsistent counts at {key}")
    if expected:
        raise ValueError(f"missing {len(expected)} rows")
    for name, steps in SCENARIOS.items():
        for i, (before, after) in enumerate(
            zip(model(steps, False), model(steps, True))
        ):
            expected_delta = tuple(b - a for b, a in zip(before, after))
            for base, revised in [("main", "cache"), ("pr", "both")]:
                a = samples[base, name, i]
                b = samples[revised, name, i]
                actual = tuple(x - y for x, y in zip(a, b))
                if actual != expected_delta:
                    raise ValueError(
                        f"{base} {name} step {i}: {actual} != {expected_delta}"
                    )
    print(
        f"PASS {len(samples) * 3} samples, three identical runs, both comparisons fit the spill model"
    )
    calls = sum(repeats for steps in SCENARIOS.values() for _, repeats in steps)
    ids = sum(n * repeats for steps in SCENARIOS.values() for n, repeats in steps)
    builds = 3 * len(VARIANTS)
    print(f"{calls * builds} measured encodes, {ids * builds} output IDs")
    print("scenario step", *VARIANTS, "(live growth in bytes)")
    for name, step in [("giant", 2), ("giant", 5), ("fill", 1)]:
        print(name, step, *(samples[v, name, step][0] for v in VARIANTS))
    for name in ("mixed", "edge", "shrink", "normal"):
        extra = [
            sum(
                samples["cache", name, i][k] - samples["main", name, i][k]
                for i in range(len(SCENARIOS[name]))
            )
            for k in (1, 2)
        ]
        print(name, "extra calls and requested bytes", *extra)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path)
    options = parser.parse_args()
    csv_path = (options.collect or Path(__file__).parent) / "retention.csv"
    if options.collect:
        collect(options.collect.resolve(), csv_path)
    check(csv_path)
