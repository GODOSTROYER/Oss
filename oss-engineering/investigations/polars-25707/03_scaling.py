"""Scaling of LazyFrame/DataFrame serialize+deserialize with payload size (random f64),
peak RSS per case in a fresh process, and CPU (not wall) time to reduce shared-machine noise.
Usage: python 03_scaling.py
"""
import subprocess, sys, textwrap
CHILD = textwrap.dedent("""
    import io, resource, sys, time
    import numpy as np, polars as pl
    kind, cols = sys.argv[1], int(sys.argv[2])
    df = pl.DataFrame(np.random.default_rng(0).random((100_000, cols)), schema=[f"c{i}" for i in range(cols)])
    o = df if kind == "DataFrame" else df.lazy()
    rss = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    r0 = rss(); c = time.process_time(); b = o.serialize(); d = time.process_time() - c; r1 = rss()
    c = time.process_time(); x = type(o).deserialize(io.BytesIO(b)); l = time.process_time() - c
    print(f"{kind} raw_MB={cols*0.8:6.1f} out_MB={len(b)/1e6:6.1f} ser_cpu={d:6.3f}s de_cpu={l:6.3f}s rss_MB start={r0:.0f} after_ser={r1:.0f} after_de={rss():.0f}")
""")
import polars; print("polars", polars.__version__)
for cols in (12, 50, 200):
    for kind in ("DataFrame", "LazyFrame"):
        print(subprocess.run([sys.executable, "-c", CHILD, kind, str(cols)], capture_output=True, text=True, check=True).stdout, end="")
