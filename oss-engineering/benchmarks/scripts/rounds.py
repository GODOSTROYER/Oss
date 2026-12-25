#!/usr/bin/env python3
"""Per-round view of a results directory written by interleaved.py.

For each benchmark prints every round's baseline and candidate criterion median, the
paired ratio, and a bootstrap 95% interval for the median ratio (10,000 resamples of the
rounds, fixed seed). With few rounds the interval is rough; it is there to show whether
a small difference is distinguishable from round-to-round variation, not as a formal test.

Usage: rounds.py <results dir>
"""
import json
import os
import random
import statistics
import sys

res = sys.argv[1]
data = {}
for rnd in sorted(d for d in os.listdir(res) if d.startswith("round")):
    for side in ("base", "cand"):
        root = os.path.join(res, rnd, side)
        for dp, _dn, fn in os.walk(root):
            if "estimates.json" in fn:
                name = os.path.relpath(dp, root)
                est = json.load(open(os.path.join(dp, "estimates.json")))
                data.setdefault(name, {}).setdefault(side, {})[rnd] = est["median"]["point_estimate"]

rng = random.Random(12345)
for name in sorted(data):
    b, c = data[name]["base"], data[name]["cand"]
    rounds = sorted(set(b) & set(c))
    ratios = [c[r] / b[r] for r in rounds]
    boots = sorted(statistics.median(rng.choices(ratios, k=len(ratios))) for _ in range(10000))
    lo, hi = boots[249], boots[9749]
    slower = sum(1 for x in ratios if x > 1)
    print(f"## {name}")
    print(f"median ratio {statistics.median(ratios):.4f}, bootstrap 95% interval {lo:.4f} to {hi:.4f}, "
          f"candidate slower in {slower} of {len(ratios)} rounds")
    print("round\tbaseline us\tcandidate us\tratio")
    for r in rounds:
        print(f"{r[-2:]}\t{b[r] / 1e3:.1f}\t{c[r] / 1e3:.1f}\t{c[r] / b[r]:.4f}")
    print()
