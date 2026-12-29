#!/usr/bin/env python3
"""Compare 12 arrow-cast pairs with six original-vs-original pairs offline.

Print one CSV row per timing to stdout and a count summary to stderr.
Ratios are medians of paired after/base times. The control labels refer to
two executions of the original. Confirm executable identity separately.
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from statistics import median

from check import RETAINED, TIMES, require, unique, verify


def read(path, pairs):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    verify(data, pairs)
    return data["rows"]


def compare(rows, label):
    stats = {}
    half = len(rows) // 2
    for key in TIMES:
        ratios = [r["after"][key] / r["base"][key] for r in rows]
        stats[key] = (median(ratios), median(ratios[:half]), median(ratios[half:]),
                      sum(x < 1 for x in ratios), sum(x > 1 for x in ratios))
    lower = sum(m < 1 for m, *_ in stats.values())
    higher = sum(m > 1 for m, *_ in stats.values())
    every = sum(n == len(rows) for _, _, _, n, _ in stats.values())
    slower = sum(n == len(rows) for *_, n in stats.values())
    # Use the closed interval so a ratio of exactly 1.10 is not flagged.
    below = sum(m < 0.9 for m, *_ in stats.values())
    above = sum(m > 1.1 for m, *_ in stats.values())
    print(f"{label} ({len(rows)} pairs, {len(stats)} timings)  "
          f"lower/higher medians {lower}/{higher}, lower/higher in every pair {every}/{slower}, "
          f"absolute median deviation >10% on {below + above} ({below} below, {above} above)",
          file=sys.stderr)
    if len(rows) == 12:
        both = sum(max(a, b) < 1 for _, a, b, *_ in stats.values())
        neither = sum(min(a, b) > 1 for _, a, b, *_ in stats.values())
        flipped = sum(min(a, b) < 1 < max(a, b) for _, a, b, *_ in stats.values())
        print(f"{label} six-pair medians  lower in both {both}, higher in both {neither}, "
              f"reversed {flipped}, tied in either {len(stats) - both - neither - flipped}",
              file=sys.stderr)
    return stats


def report(args):
    final = read(args.measurements, 12)
    control = read(args.baseline_control, 6)
    early = read(args.preliminary, 12) if args.preliminary else []
    # check.verify has already checked stability within each side of each run.
    for key in RETAINED:
        base = final[0]["base"][key]
        require(control[0]["base"][key] == control[0]["after"][key] == base,
                f"Control retention differs from the original for {key}")
        if early:
            for side in ("base", "after"):
                require(early[0][side][key] == final[0][side][key],
                        f"Preliminary {side} retention changed for {key}")
    samples = [tuple(s[k] for k in TIMES) for r in final + control + early for s in r.values()]
    require(len(samples) == len(set(samples)), "Repeated complete process timing vector")

    changes = [final[0]["after"][k] - final[0]["base"][k] for k in RETAINED]
    print(f"Retained bytes  {sum(x < 0 for x in changes)} lower, {sum(x > 0 for x in changes)} higher, "
          f"{changes.count(0)} unchanged. Both payloads stayed at 13 bytes.", file=sys.stderr)
    times = compare(final, "Final")
    aa = compare(control, "Identical baseline control")
    prior = compare(early, "Preliminary") if early else {}
    writer = csv.writer(sys.stdout, lineterminator="\n")
    fields = ["ratio", "first6_ratio", "last6_ratio", "lower_pairs", "higher_pairs"]
    writer.writerow(["metric", "base_us", "after_us", *fields, "control_ratio", "control_over_10pct",
                     *(f"preliminary_{f}" for f in fields if early)])
    for key in TIMES:
        medians = [median(r[side][key] for r in final) for side in ("base", "after")]
        ratio = aa[key][0]
        writer.writerow([key, *medians, *times[key], ratio, int(not 0.9 <= ratio <= 1.1),
                         *prior.get(key, ())])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurements", type=Path)
    parser.add_argument("baseline_control", type=Path)
    parser.add_argument("--preliminary", type=Path, help="12 earlier pairs of the same builds")
    try:
        report(parser.parse_args())
    except (ValueError, KeyError, TypeError, AttributeError, OSError, OverflowError) as exc:
        parser.error(str(exc))
