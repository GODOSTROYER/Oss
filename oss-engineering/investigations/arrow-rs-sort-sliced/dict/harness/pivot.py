"""Pivot a sweep file: python3 pivot.py FILE ALGO_COLUMN_SUBSTRING"""
import re, sys
lines = open(sys.argv[1]).read().split("\nBytes requested")[0].splitlines()
head = [x.strip() for x in lines[0].split("|")]
col = next(i for i, h in enumerate(head) if h.startswith(sys.argv[2]))
t, ns, rs = {}, [], []
for l in lines[2:]:
    f = [x.strip() for x in l.split("|")]
    if len(f) <= col:
        continue
    n, r = int(f[2]), float(f[3])
    t.setdefault(f[1], {})[n, r] = re.search(r"\((.*)x\)", f[col]).group(1)
    ns += [n] if n not in ns else []
    rs += [r] if r not in rs else []
for r in rs:
    print(f"\n{sys.argv[2]} / rank_all time, values/rows = {r}")
    print("case".ljust(20), *[str(n).rjust(7) for n in ns])
    for c in t:
        print(c.ljust(20), *[t[c].get((n, r), "-").rjust(7) for n in ns])
