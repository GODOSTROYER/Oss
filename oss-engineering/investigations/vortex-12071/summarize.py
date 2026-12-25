"""Baseline Dict::execute vs the prototype's Dict::execute (column push_min_us of each binary)."""
import csv, sys
def load(ps, col):
    d = {}
    for p in ps:
        for r in csv.DictReader(open(p)):
            k = (r["encoding"], r["codes"], int(r["values"])); d[k] = min(d.get(k, 1e18), float(r[col]))
    return d
R = "results/"
base = [R + f for f in ("micro-run2.csv", "micro-run3-baseline.csv", "micro-run4-baseline.csv")]
pat = [R + f for f in ("micro-patched-run1.csv", "micro-patched-run2.csv")]
b, p = load(base, "push_min_us"), load(pat, "push_min_us")
bb, pb = load(base, "push_bytes"), load(pat, "push_bytes")
print(f"{'encoding':20}{'codes':10}{'rows/val':>9}{'base us':>9}{'proto us':>9}{'speedup':>9}{'base KB':>9}{'proto KB':>9}")
for k in b:
    print(f"{k[0]:20}{k[1]:10}{65536/k[2]:9.2f}{b[k]:9.1f}{p[k]:9.1f}{b[k]/p[k]:9.2f}{bb[k]/1e3:9.0f}{pb[k]/1e3:9.0f}")
