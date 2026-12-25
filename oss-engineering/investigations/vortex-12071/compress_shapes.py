"""Which tree does the default compressor / writer build for low-cardinality columns? (vortex-data wheel)"""
import sys, vortex as vx, numpy as np, pyarrow as pa
out = sys.argv[1]; N = 65536
def show(n, a):
    t = vx.compress(vx.array(pa.array(a))).display_tree()
    print("== compress", n); print("\n".join(l[:110] for l in t.splitlines() if "len=" in l))
r = np.random.default_rng(0)
real = r.normal(size=3000)
show("real-valued f64, 3000 distinct", r.choice(real, N))
two = np.where(np.arange(3000) % 50 == 7, r.normal(size=3000) * np.pi, np.round(r.uniform(1, 9000, 3000), 2))
show("2-decimal f64, 3000 distinct, 2% real-valued", r.choice(two, N))
show("i64 10^15 + rand(10^9), 3000 distinct", r.choice(10**15 + r.integers(0, 10**9, 3000), N))
for n, d in (("real_f64", real), ("i64", 10**15 + r.integers(0, 10**9, 3000))):
    for distinct in (3000, 9000):
        d2 = r.normal(size=distinct) if n == "real_f64" else 10**15 + r.integers(0, 10**9, distinct)
        p = f"{out}/w.vortex"; vx.io.write(pa.table({"a": r.choice(d2, 1 << 19)}), p)
        c = next(iter(vx.open(p).scan(["a"]))).display_tree().splitlines()
        import os
        print("== written", n, distinct, "distinct, file bytes", os.path.getsize(p)); print("\n".join(l[:110] for l in c if "len=" in l)[:700])
