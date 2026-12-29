#!/usr/bin/env python3
"""Report ordinary Vortex timings and baseline drift for each named input.

Use the main and sweep comparisons (12 pairs each) and their respective
original-vs-original controls (six pairs each). Also validate staged timings.
CSV goes to stdout and counts to stderr. Verify binary identity separately.
"""

import argparse
import csv
import json
import math
import runpy
import sys
from pathlib import Path
from statistics import median

import ratios
from verify_pairs import distinct_fields, fixtures, labels, require

summarize = runpy.run_path(str(Path(__file__).resolve().parents[1] / "paired.py"))["summarize"]


def read(path, count, keys, seen):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=distinct_fields)
    require(set(data) == {"rows", "summary"}, "Expected rows and summary")
    rows, saved = data["rows"], data["summary"]
    require(len(rows) == count, f"Expected {count} pairs in {path.name}")
    require(list(saved) == keys, f"Unexpected summary labels in {path.name}")
    # paired.py checks alternating order, positive finite times and equal metric sets.
    expected = summarize(rows)
    for row in rows:
        for sample in row.values():
            require(list(sample) == keys, f"Unexpected input order in {path.name}")
            vector = tuple(sample.values())
            require(vector not in seen, f"Repeated process timings in {path.name}")
            seen.add(vector)
    for k in keys:
        require(saved[k] == expected[k] and expected[k]["min"] > 0
                and all(type(v) in (int, float) and math.isfinite(v) for v in saved[k].values()),
                f"Invalid summary for {k} in {path.name}")
    return rows, expected


def direction(ratio):
    return "lower" if ratio < 1 else "higher" if ratio > 1 else "equal"


def compare(suite, timing, control, keys, count):
    require(len(keys) == len(set(keys)) == count * 2, f"Unexpected {suite} fixture count")
    require(keys[1::2] == [k + "_staged" for k in keys[::2]], "Unexpected strategy labels")
    seen = set()
    rows, stats = read(timing, 12, keys, seen)
    _, aa = read(control, 6, keys, seen)
    out = []
    for k in keys[::2]:
        rs = [row["after"][k] / row["base"][k] for row in rows]
        left, right = median(rs[:6]), median(rs[6:])
        s, noise = stats[k], aa[k]["ratio"]
        out.append(dict(suite=suite, name=k, base_us=s["base"], after_us=s["after"],
                        ratio=s["ratio"], first6_ratio=left, last6_ratio=right,
                        first6_direction=direction(left), last6_direction=direction(right),
                        faster_pairs=sum(r < 1 for r in rs), slower_pairs=s["higher"],
                        control_ratio=noise, control_over_10pct=int(not 0.90 <= noise <= 1.10)))
    return out


def report(rows):
    lower = sum(r["ratio"] < 1 for r in rows)
    higher = sum(r["ratio"] > 1 for r in rows)
    both = sum(r["first6_direction"] == r["last6_direction"] == "lower" for r in rows)
    slower = sum(r["first6_direction"] == r["last6_direction"] == "higher" for r in rows)
    flips = sum({r["first6_direction"], r["last6_direction"]} == {"lower", "higher"} for r in rows)
    low = sum(r["control_ratio"] < 0.9 for r in rows)
    high = sum(r["control_ratio"] > 1.1 for r in rows)
    print(f"{rows[0]['suite']}  {len(rows)} ordinary times and {len(rows)} staged checked. "
          f"Ordinary medians lower/higher {lower}/{higher}. Both halves lower/higher {both}/{slower}, "
          f"reversed {flips}, tied in either {len(rows) - both - slower - flips}. "
          f"Control median >10% from 1 on {low + high} ({low} below, {high} above).",
          file=sys.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("main", "main_control", "sweep", "sweep_control"):
        parser.add_argument(arg, type=Path)
    a = parser.parse_args()
    try:
        main = compare("main", a.main, a.main_control, labels(fixtures()), 52)
        sweep = compare("sweep", a.sweep, a.sweep_control, list(ratios.names()), 28)
    except (ValueError, AttributeError, KeyError, IndexError, TypeError, OSError, OverflowError) as exc:
        parser.error(str(exc))
    writer = csv.DictWriter(sys.stdout, list(main[0]), lineterminator="\n")
    writer.writeheader()
    for group in (main, sweep):
        writer.writerows(group)
        report(group)
