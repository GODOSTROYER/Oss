#!/usr/bin/env python3
"""Summarises the alternating timing harness output (timing-<side>-<round>.tsv).

Each file holds `case<TAB>median us<TAB>min us<TAB>samples` for one run of the timing
binary. For every case this prints the median across rounds of the per-run medians for
baseline and candidate, and the candidate/baseline ratio computed per round (the two runs
of a round are adjacent in time), summarised as median and min-max.

Usage: harness_summary.py <dir> [--md]
"""
import glob
import os
import re
import statistics
import sys

d = sys.argv[1]
md = "--md" in sys.argv
data, order = {}, []
for f in sorted(glob.glob(os.path.join(d, "timing-*-*.tsv"))):
    side, rnd = re.match(r"timing-(base|cand)-(\d+)\.tsv", os.path.basename(f)).groups()
    for line in open(f):
        name, med, _mn, _n = line.rstrip("\n").split("\t")
        if name not in data:
            data[name] = {"base": {}, "cand": {}}
            order.append(name)
        data[name][side][int(rnd)] = float(med)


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
        print(f"| {name} | {len(rounds)} | {fmt(bm)} | {fmt(cm)} | {rm:.3f} ({lo:.3f}-{hi:.3f}) |")
    else:
        print(f"{name}\t{len(rounds)}\t{fmt(bm)}\t{fmt(cm)}\t{rm:.3f}\t{lo:.3f}\t{hi:.3f}")
