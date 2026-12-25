"""Compare current per-element formatting on `main` with a naive whole-list conversion.

usage: PYTHONPATH=<datasets clone>/src python edge_cases.py {numpy|jax|jax64|tf}
"""
import sys, warnings
import numpy as np
warnings.filterwarnings("ignore")
backend = sys.argv[1]
if backend == "numpy":
    from datasets.formatting.np_formatter import NumpyFormatter as F
    naive = lambda v, kw: np.asarray(v, **kw)
elif backend.startswith("jax"):
    import jax, jax.numpy as jnp
    jax.config.update("jax_enable_x64", backend == "jax64")
    from datasets.formatting.jax_formatter import JaxFormatter as F
    naive = lambda v, kw: jnp.array(v, **kw)
else:
    import tensorflow as tf
    from datasets.formatting.tf_formatter import TFFormatter as F
    naive = lambda v, kw: tf.convert_to_tensor(v, **kw)

def d(x):
    if isinstance(x, list):
        return "list[" + ", ".join(d(i) for i in x[:3]) + "]"
    if isinstance(x, np.ndarray) and x.dtype == object:
        return f"obj{x.shape}[" + ", ".join(d(i) for i in x.ravel()[:3]) + "]"
    if hasattr(x, "dtype"):
        w = f" weak={x.weak_type}" if hasattr(x, "weak_type") else ""
        dt = getattr(x.dtype, "name", str(x.dtype))
        try: v = np.asarray(x).ravel()[:3].tolist()
        except Exception: v = str(x)[:50]
        return f"{type(x).__name__}<{dt}>{tuple(x.shape)}{w}={v}"
    return repr(x)[:60]

def run(f):
    try: return d(f())
    except Exception as e: return f"{type(e).__name__}: {str(e)[:70]}"

I=2**31; L=2**63
cases = {
 "int 1d": [1,2,3], "int 2d": [[1,2],[3,4]], "float": [1.5,2.5], "bool": [True,False],
 "tuple": (1,2), "list of tuples": [(1,2),(3,4)], "nan/inf": [float("nan"), float("inf")],
 "float rounding": [0.1, 1e300], "len1": [5],
 "int>int32": [I, I+1], "int32+int64 mix": [1, 2**40], "int64+int32 mix": [2**40, 1],
 "uint64 uniform": [L, L+1], "int64+uint64": [1, L], "uint64+int64": [L, 1], ">uint64": [2**64, 2**64], ">uint64 mix": [1, 2**64],
 "2d int64+uint64": [[1,2],[3,L]],
 "int+float": [1,2.5], "bool+int": [True,1], "ragged": [[1,2],[3]], "ragged inner": [[[1,2]],[[3,4,5]]],
 "empty": [], "nested empty": [[]], "nested empties": [[],[]], "None": [1,None], "None row": [[1,2],None], "all None": [None,None],
 "str": ["a","bcd"], "bytes": [b"a",b"bcd"], "list of dict": [{"a":[1,2]},{"a":[3,4]}], "np scalars": [np.int64(1),np.int64(2)],
 "np arrays": [np.arange(2),np.arange(2)], "depth mix": [1,[2,3]],
}
for k,v in cases.items():
    old, new = run(lambda: F().recursive_tensorize({"x": v})["x"]), run(lambda: naive(v, {}))
    print(f"{'same' if old==new else 'DIFF':4} | {k:16} | {old} | {new}")
print("--- kwargs")
if backend == "numpy": kws=[{"dtype":np.float32},{"dtype":np.int8},{"dtype":object},{"dtype":str},{"order":"F"}]
elif backend.startswith("jax"): kws=[{"dtype":jnp.float32},{"dtype":jnp.int8}]
else: kws=[{"dtype":tf.float32},{"dtype":tf.int8}]
for kw in kws:
    for k,v in {"int 2d":[[1,2],[3,40]],"float":[1.5,2.5],"bool":[True,False],"int8 ovf":[1,300],"int32+int64 mix":[1,2**40],"int64+uint64":[1,L], "2**24+1":[2**24+1,1]}.items():
        old, new = run(lambda: F(**kw).recursive_tensorize({"x": v})["x"]), run(lambda: naive(v, kw))
        print(f"{'same' if old==new else 'DIFF':4} | {kw} {k:14} | {old} | {new}")
