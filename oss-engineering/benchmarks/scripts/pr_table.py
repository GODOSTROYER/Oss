#!/usr/bin/env python3
"""Renders a results directory written by interleaved.py as the table used in the pull
request draft: Workload | Baseline | Proposed | Change | Variability.

Baseline and Proposed are the median across rounds of criterion's median estimate.
Change is the median of the per-round ratio proposed/baseline, written as a percentage.
Variability is the min-max of that per-round ratio, as percentages.

Usage: pr_table.py <results directory or Criterion zip>
"""
import statistics
import sys

from report_data import change as pct, read_comparison

data, titles = read_comparison(sys.argv[1])


def fmt(ns):
    for unit, f in (("s", 1e9), ("ms", 1e6), ("us", 1e3)):
        if ns >= f:
            return f"{ns / f:.3g} {unit}" if ns / f >= 100 else f"{ns / f:.2f} {unit}"
    return f"{ns:.0f} ns"


def key(name):
    t = titles.get(name, name)
    # Group each sliced case with its compact twin, sliced first
    return (t.replace("sort sliced ", "sort "), 0 if "sliced" in t else 1)


print("| Workload | Baseline | Proposed | Change | Variability (per-round change, min to max) |")
print("|---|---|---|---|---|")
for name in sorted(data, key=key):
    d = data[name]
    rounds = sorted(set(d.get("base", {})) & set(d.get("cand", {})))
    if not rounds:
        continue
    b = statistics.median(d["base"][r] for r in rounds)
    c = statistics.median(d["cand"][r] for r in rounds)
    ratios = [d["cand"][r] / d["base"][r] for r in rounds]
    print(f"| `{titles.get(name, name)}` | {fmt(b)} | {fmt(c)} | {pct(statistics.median(ratios))} | "
          f"{pct(min(ratios))} to {pct(max(ratios))} |")
