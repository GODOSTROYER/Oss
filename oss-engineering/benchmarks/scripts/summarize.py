#!/usr/bin/env python3
"""Summarises a results directory written by interleaved.py.

For each benchmark: per-round criterion median point estimates for baseline and
candidate, the median across rounds, the min-max range across rounds, and the ratio
candidate/baseline computed per round (paired) and summarised.

Usage: summarize.py <results dir> [--md]
"""
import json
import os
import statistics
import sys

res = sys.argv[1]
md = "--md" in sys.argv
data = {}
for rnd in sorted(d for d in os.listdir(res) if d.startswith("round")):
    for side in ("base", "cand"):
        root = os.path.join(res, rnd, side)
        for dp, _dn, fn in os.walk(root):
            if "estimates.json" in fn:
                name = os.path.relpath(dp, root)
                est = json.load(open(os.path.join(dp, "estimates.json")))
                data.setdefault(name, {}).setdefault(side, {})[rnd] = est["median"]["point_estimate"]


def fmt(ns):
    for unit, f in (("s", 1e9), ("ms", 1e6), ("us", 1e3)):
        if ns >= f:
            return f"{ns / f:.3f} {unit}"
    return f"{ns:.1f} ns"


rows = []
for name in sorted(data):
    b, c = data[name].get("base", {}), data[name].get("cand", {})
    rounds = sorted(set(b) & set(c))
    if not rounds:
        continue
    bm = statistics.median(b[r] for r in rounds)
    cm = statistics.median(c[r] for r in rounds)
    ratios = [c[r] / b[r] for r in rounds]
    rows.append((name, len(rounds), bm, min(b[r] for r in rounds), max(b[r] for r in rounds),
                 cm, min(c[r] for r in rounds), max(c[r] for r in rounds),
                 statistics.median(ratios), min(ratios), max(ratios)))

if md:
    print("| Benchmark | Rounds | Baseline median (min-max) | Candidate median (min-max) | Candidate / baseline, median of paired rounds (min-max) |")
    print("|---|---|---|---|---|")
    for n, k, bm, bl, bh, cm, cl, ch, rm, rl, rh in rows:
        print(f"| `{n}` | {k} | {fmt(bm)} ({fmt(bl)} - {fmt(bh)}) | {fmt(cm)} ({fmt(cl)} - {fmt(ch)}) | {rm:.3f} ({rl:.3f} - {rh:.3f}) |")
else:
    for n, k, bm, bl, bh, cm, cl, ch, rm, rl, rh in rows:
        print(f"{n}\trounds={k}\tbase={fmt(bm)} [{fmt(bl)}..{fmt(bh)}]\tcand={fmt(cm)} [{fmt(cl)}..{fmt(ch)}]\tratio={rm:.3f} [{rl:.3f}..{rh:.3f}]")
