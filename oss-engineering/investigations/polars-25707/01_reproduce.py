"""Pickle size and time, DataFrame vs LazyFrame, plus encoding proof.
Usage: python 01_reproduce.py [rows cols reps]
"""
import pickle, statistics, sys, time
import numpy as np
import polars as pl

rows, cols, reps = (int(x) for x in (sys.argv[1:4] or (100_000, 100, 5)))
print("polars", pl.__version__, "rows", rows, "cols", cols, "reps", reps)
rng = np.random.default_rng(0)


def bench(obj):
    d, l = [], []
    for _ in range(reps):
        t = time.perf_counter(); b = pickle.dumps(obj); d.append(time.perf_counter() - t)
        t = time.perf_counter(); pickle.loads(b); l.append(time.perf_counter() - t)
    return len(b), statistics.median(d), min(d), statistics.median(l), min(l)


frames = {
    "f64 random": pl.DataFrame(rng.random((rows, cols)), schema=[f"c{i}" for i in range(cols)]),
    "i64 small": pl.DataFrame(rng.integers(0, 100, (rows, cols)), schema=[f"c{i}" for i in range(cols)]),
}
for name, df in frames.items():
    a, b = bench(df), bench(df.lazy())
    for k, r in (("DataFrame", a), ("LazyFrame", b)):
        print(f"{name:11} {k} bytes={r[0]:>11} dumps med/min={r[1]:.3f}/{r[2]:.3f}s loads med/min={r[3]:.3f}/{r[4]:.3f}s")
    print(f"{name:11} ratio size={b[0]/a[0]:.3f} dumps={b[1]/a[1]:.1f}x loads={b[3]/a[3]:.1f}x")

# Deterministic: how many bytes one payload byte costs, by value.
n = 100_000
for v in (1, 127, 128, 200, 255):
    d = pl.DataFrame({"a": np.full(n, v, dtype=np.uint8)})
    print(f"u8 value {v:3}: DataFrame {len(d.serialize())}, LazyFrame {len(d.lazy().serialize())}")
s = pl.DataFrame({"a": np.full(64, 255, np.uint8)}).lazy().serialize()
print("raw LazyFrame bytes around the 0xff run:", s[s.find(b"\xcc\xff\xcc\xff"):][:16].hex(" "))
