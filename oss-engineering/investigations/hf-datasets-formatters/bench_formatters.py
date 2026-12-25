"""Call counts and timings of <Formatter>.recursive_tensorize on uniform nested Python lists.
usage: PYTHONPATH=<tree>/src python bench_formatters.py {numpy|jax|tf}"""
import sys, time, statistics as st
import numpy as np
b = sys.argv[1]
if b == "numpy":
    from datasets.formatting.np_formatter import NumpyFormatter as F
elif b == "jax":
    from datasets.formatting.jax_formatter import JaxFormatter as F
else:
    import tensorflow as tf
    from datasets.formatting.tf_formatter import TFFormatter as F
f = F()
calls = {"_tensorize": 0, "_consolidate": 0}
class C(F):
    def _tensorize(self, v): calls["_tensorize"] += 1; return super()._tensorize(v)
    def _consolidate(self, v): calls["_consolidate"] += 1; return super()._consolidate(v)
c = C()
def img(n): return [[[(i*7+j*3+k) % 256 for k in range(n)] for j in range(n)] for i in range(3)]
inputs = {"tokens 128": list(range(128)), "tokens 512": list(range(512)), "tokens 2048": list(range(2048)), "tokens 8192": list(range(8192)),
          "3x16x16": img(16), "3x32x32": img(32), "3x64x64": img(64), "floats 512": [i/3 for i in range(512)],
          "ragged 8x~64": [list(range(60+i)) for i in range(8)], "mixed 512 (last float)": list(range(511))+[0.5], "strings 512": ["a"]*512, "len 1": [1], "len 4": [1,2,3,4]}
for name, v in inputs.items():
    f.recursive_tensorize({"x": v})
    for k in calls: calls[k] = 0
    c.recursive_tensorize({"x": v})
    ts = []
    t_end = time.perf_counter() + (0.6 if b == "numpy" else 1.5)
    while time.perf_counter() < t_end or len(ts) < 3:
        t = time.process_time() if False else time.perf_counter(); f.recursive_tensorize({"x": v}); ts.append(time.perf_counter() - t)
    print(f"{b:5} {name:24} _tensorize={calls['_tensorize']:6} _consolidate={calls['_consolidate']:4}  min={min(ts)*1e3:9.4f} ms  median={st.median(ts)*1e3:9.4f} ms  n={len(ts)}")
