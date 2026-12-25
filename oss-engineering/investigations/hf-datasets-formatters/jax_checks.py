"""weak_type: which path yields weak arrays on main, does it matter, and cost of list vs numpy input to jnp.array."""
import timeit, numpy as np, jax, jax.numpy as jnp
from datasets import Dataset, IterableDataset
d = {"x": [[1,2,3],[4,5,6]], "y": [[1.5,2.5],[3.5,4.5]]}
def gen(): yield from ({"x": a, "y": b} for a, b in zip(d["x"], d["y"]))
for name, ds in {"map-style": Dataset.from_dict(d).with_format("jax"),
                 "iterable, arrow-backed": Dataset.from_dict(d).to_iterable_dataset().with_format("jax"),
                 "iterable after map": Dataset.from_dict(d).to_iterable_dataset().map(lambda e: e).with_format("jax"),
                 "generator": IterableDataset.from_generator(gen).with_format("jax")}.items():
    ex = next(iter(ds)); print(f"{name:24} x: {ex['x'].dtype} weak={ex['x'].weak_type}   y: {ex['y'].dtype} weak={ex['y'].weak_type}")
w = jnp.stack([jnp.array(1), jnp.array(2)]); s = jnp.array([1, 2]); u8 = jnp.array([1, 2], dtype=jnp.uint8)
print("weak int32 + uint8 ->", (w+u8).dtype, "| strong int32 + uint8 ->", (s+u8).dtype)
fw = jnp.stack([jnp.array(1.), jnp.array(2.)]); fs = jnp.array([1., 2.]); bf = jnp.array([1, 2], dtype=jnp.bfloat16)
print("weak float32 + bfloat16 ->", (fw+bf).dtype, "| strong float32 + bfloat16 ->", (fs+bf).dtype)
try: print("wrap via numpy:", jnp.array(np.asarray([1, 2**40]), dtype=jnp.int32))
except Exception as e: print("via numpy raises", type(e).__name__, e)
L = list(range(512))
for n, f in {"jnp.array(list)": lambda: jnp.array(L), "jnp.array(np.asarray(list))": lambda: jnp.array(np.asarray(L))}.items():
    print(n, f"{min(timeit.repeat(f, number=200, repeat=5))/200*1e3:.4f} ms")
