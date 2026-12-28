#!/usr/bin/env python3
"""Summarises the alternating timing harness output (timing-<side>-<round>.tsv).

Each file holds `case<TAB>median us<TAB>min us<TAB>samples` for one run of the timing
binary. For every case this prints the median across rounds of the per-run medians for
baseline and candidate, and the candidate/baseline ratio computed per round (the two runs
of a round are adjacent in time), summarised as median and min-max.

Usage: harness_summary.py <dir> [--md] [--rounds 8]
"""
import argparse
import re
import statistics
from pathlib import Path

from report_data import read_timing, require, tsv

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("directory", type=Path)
parser.add_argument("--md", action="store_true")
parser.add_argument("--rounds", type=int, help="expected pairs, including any missing final round")
args = parser.parse_args()
d, md = args.directory, args.md
if (d / "cases.txt").exists():
    order = (d / "cases.txt").read_text().splitlines()
    actual = max((int(m[1]) for p in d.iterdir()
                  if (m := re.fullmatch(r"timing-(?:base|cand)-(\d+)\.tsv", p.name))), default=0)
    data = read_timing(d, order, actual if args.rounds is None else args.rounds)
else:
    # Older archives have no cases.txt or completion markers.
    order = [row[0] for row in tsv(d / "timing-base-1.tsv")]
    data = {name: {"base": {}, "cand": {}} for name in order}
    for f in sorted(d.glob("timing-*-*.tsv")):
        side, rnd = re.fullmatch(r"timing-(base|cand)-(\d+)\.tsv", f.name).groups()
        rows = tsv(f)
        require([row[0] for row in rows] == order, f"inconsistent timing cases in {f}")
        for name, med, _mn, _n in rows:
            data[name][side][int(rnd)] = float(med)
    expected = args.rounds if args.rounds is not None else len(data[order[0]]["base"])
    require(all(set(values) == set(range(1, expected + 1)) for case in data.values()
                for values in case.values()), "incomplete timing pairs")


def fmt(us):
    if us >= 1000:
        return f"{us / 1000:.2f} ms"
    if us >= 10:
        return f"{us:.1f} us"
    return f"{us:.2f} us"


if md:
    print("| Input | Rounds | Baseline | Candidate | Candidate / baseline per round: median (min-max) |")
    print("|---|---|---|---|---|")
for name in order:
    b, c = data[name]["base"], data[name]["cand"]
    rounds = sorted(set(b) & set(c))
    if not rounds:
        continue
    ratios = [c[r] / b[r] for r in rounds]
    bm, cm = statistics.median(b[r] for r in rounds), statistics.median(c[r] for r in rounds)
    rm, lo, hi = statistics.median(ratios), min(ratios), max(ratios)
    if md:
        print(f"| `{name}` | {len(rounds)} | {fmt(bm)} | {fmt(cm)} | {rm:.3f} ({lo:.3f}-{hi:.3f}) |")
    else:
        print(f"{name}\t{len(rounds)}\t{fmt(bm)}\t{fmt(cm)}\t{rm:.3f}\t{lo:.3f}\t{hi:.3f}")
