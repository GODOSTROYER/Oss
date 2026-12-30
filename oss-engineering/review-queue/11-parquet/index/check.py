"""Independently reconstruct the decoder matrix and check the public reader measurements."""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZES = (1, 2, 3, 7, 8, 9, 31, 64, 127, 255, 256, 511, 512, 1023, 1024, 1025, 2047, 2051, 8192)
MODES = ("skip", "tail", "single", "batch", "mixed")
PATHS = (1 + 32 * 3) * 2
COLUMNS = (
    "length",
    "mode",
    "paths",
    "decoded",
    "base_initial",
    "base_end",
    "after_initial",
    "after_end",
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def collect(paths, dest):
    tables = []
    for path, struct_bytes in zip(paths, (128, 136), strict=True):
        text = path.read_text()
        require(
            re.findall(r"STRUCT (\d+)$", text, re.MULTILINE) == [str(struct_bytes)],
            "decoder layout",
        )
        require("test result: ok." in text and "0 failed;" in text, "incomplete decoder tests")
        for name in ("declared_counts_and_padding", "refill_validation_boundaries"):
            require(f"dictionary_{name} ... ok" in text, f"missing {name} test")
        tables.append([s[7:].split(",") for s in text.splitlines() if s.startswith("MATRIX ")])
    with dest.open("x", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(COLUMNS)
        for base, after in zip(*tables, strict=True):
            require(base[:4] == after[:4], "different decoded values")
            writer.writerow(base + after[4:])


def sizes(n, mode):
    if mode == "skip":
        return 0, 0
    if mode == "tail":
        return min(n, 3), min(n, 3)
    if mode != "mixed":
        return n, min(n, 1024)
    remaining = n - n // 3
    scratch = min(1024, remaining)
    decoded = 0
    while remaining:
        for take, skip in zip((1, 9, 33, 3, 1031), (7, 2, 11, 0, 121), strict=True):
            decoded += min(remaining, take)
            remaining = max(remaining - take - skip, 0)
    return decoded, scratch


def matrix(path):
    with path.open(newline="") as src:
        records = csv.reader(src)
        require(next(records) == list(COLUMNS), "wrong matrix columns")
        total = values = 0
        for n in SIZES:
            for mode in MODES:
                count, slots = sizes(n, mode)
                row = [n, mode, PATHS, count * PATHS, 1024, 1024, 0, slots]
                require(next(records, None) == list(map(str, row)), f"bad row {n} {mode}")
                total += PATHS
                values += count * PATHS
        require(next(records, None) is None, "extra matrix rows")
    print(f"Matched {total:,} decoder paths and {values:,} decoded indices per build.")
    print("On 64-bit Linux the decoder itself grew from 128 to 136 bytes.")


def saved_bytes(label):
    """Predict the byte delta for every touched data page in workload.rs."""
    family, size, mode = label.split("-")
    if family == "plain":
        return 0
    rows = 65_536
    page = int(size)
    start, count = {
        "full": (0, rows),
        "head": (0, 3),
        "tail": (rows - 3, 3),
        "cross": (rows // 2 - 13, 31),
    }[mode]
    saved = 0
    for first in range(start // page * page, start + count, page):
        levels = min(page, rows - first)
        # V1 has a level count. Only non-null values consume dictionary indices.
        skipped = sum(family == "binary" or row % 11 != 3 for row in range(first, start))
        saved += (1024 - min(1024, levels - skipped)) * 4
    return saved


def validate_readers(directory):
    sys.path.insert(0, str(HERE.parents[1]))
    import paired

    expected = {
        f"{family}-{page}-{mode}"
        for family in ("binary", "utf8", "plain")
        for page in ((64,) if family == "plain" else (64, 511, 1024, 8192))
        for mode in ("full", "head", "tail", "cross")
    }
    wide = set(json.loads((HERE.parent / "measurements.json").read_bytes())["summary"])
    require(len(wide) == 24, "missing earlier reader workloads")
    for label in ("bytes", "time", "time-control", "wide", "wide-control"):
        data = json.loads((directory / (label + "-measurements.json")).read_bytes())
        result = paired.summarize(data["rows"])
        names = wide if label.startswith("wide") else expected
        require(set(result) == names and data["summary"] == result, f"{label} coverage")
        count = len(data["rows"])
        pairs = 6 if label == "bytes" or label.endswith("-control") else 12
        require(count == pairs, "wrong pair count")
        if label == "bytes":
            for case, row in result.items():
                require(row["min"] == row["max"], f"allocation ratio changed for {case}")
                require(row["base"] - row["after"] == saved_bytes(case), f"page model for {case}")
                for side in ("base", "after"):
                    require(
                        all(r[side][case] == row[side] for r in data["rows"]), f"unstable {case}"
                    )
            print("All 36 allocation differences matched the page model.")
        print(f"{label}, {count} pairs, {len(result)} workloads")
        print("lower in every pair", sum(s["max"] < 1 for s in result.values()))
        print("equal throughout", sum(s["min"] == s["max"] == 1 for s in result.values()))
        print("higher in every pair", sum(s["min"] > 1 for s in result.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path, nargs=2, metavar=("BASE_LOG", "AFTER_LOG"))
    parser.add_argument("--directory", type=Path, default=HERE)
    parser.add_argument("--matrix-only", action="store_true")
    args = parser.parse_args()
    target = args.directory / "matrix.csv"
    if args.collect:
        collect(args.collect, target)
    matrix(target)
    if not args.matrix_only:
        validate_readers(args.directory)
