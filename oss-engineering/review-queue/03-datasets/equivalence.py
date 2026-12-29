"""Compare PYTHONPATH=<candidate>/src to the clean formatter modules.

Run with a backend name (numpy, jax, jax64, tf) and the clean checkout path.
The default and x64 JAX modes must run in separate processes.
Use --outputs-only to compare behavior without requiring our call counts.
"""

import argparse
import warnings
from importlib import import_module
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("backend", choices=("numpy", "jax", "jax64", "tf"))
parser.add_argument("baseline", type=Path, help="clean Datasets checkout")
parser.add_argument(
    "--outputs-only",
    action="store_true",
    help="skip only the local proposal's _tensorize call-count checks",
)
args = parser.parse_args()
backend = args.backend
if backend.startswith("jax"):
    import jax

    jax.config.update("jax_enable_x64", backend == "jax64")
    kwargs = [
        {"dtype": np.float16},
        {"dtype": None},
        {"ndmin": 2},
        {"copy": False},
        {"device": str(jax.devices()[-1])},
    ]
    tag, cls = "jax", "Jax"
elif backend == "tf":
    import tensorflow as tf

    kwargs = [
        {"dtype": tf.int32},
        {"dtype": None},
        {"dtype": tf.float32},
        {"dtype_hint": tf.int32},
    ]
    tag, cls = "tf", "TF"
else:
    kwargs = [
        {"dtype": np.float32},
        {"dtype": None},
        {"dtype": str},
        {"dtype": object},
        {"order": "F"},
        {"order": "K"},
        {"dtype": np.uint8},
        {"copy": False},
    ]
    tag, cls = "np", "Numpy"
name = f"datasets.formatting.{tag}_formatter"
module = import_module(name)
spec = spec_from_file_location(
    name + "_base",
    args.baseline / "src" / "datasets" / "formatting" / f"{tag}_formatter.py",
)
if Path(spec.origin).samefile(module.__file__):
    raise ValueError("Pass a distinct clean checkout for the baseline")
base_module = module_from_spec(spec)
spec.loader.exec_module(base_module)
Old = getattr(base_module, cls + "Formatter")
New = getattr(module, cls + "Formatter")


def sig(x):
    if isinstance(x, dict):
        return (type(x), [(k, sig(v)) for k, v in x.items()])
    if isinstance(x, (list, tuple)):
        return (type(x), [sig(v) for v in x])
    if backend == "tf" and isinstance(x, tf.RaggedTensor):
        return (type(x), x.dtype, x.shape, x.to_list())
    if hasattr(x, "dtype"):
        a = np.asarray(x)
        attrs = (
            (x.weak_type, x.devices(), x.committed) if hasattr(x, "weak_type") else None
        )
        flags = (
            (a.flags.c_contiguous, a.flags.f_contiguous, a.flags.writeable, a.strides)
            if backend == "numpy"
            else None
        )
        return (
            type(x),
            a.dtype,
            a.shape,
            attrs,
            flags,
            [sig(v) for v in a.ravel()] if a.dtype == object else a.tobytes(),
        )
    return (type(x), x)


def run(fmt, x):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            y = fmt.recursive_tensorize({"x": x})["x"]
        except Exception as err:
            z = (type(err), str(err))
        else:
            z = sig(y)
        return z, [(a.category, str(a.message)) for a in w]


class Int(int):
    pass


class OddList(list):
    def __getitem__(self, index):
        raise AssertionError("unexpected indexing")

    def __len__(self):
        raise AssertionError("unexpected length check")

    def __iter__(self):
        return iter([4, 5, 6])


class OddTuple(tuple):
    def __getitem__(self, index):
        raise AssertionError("unexpected indexing")

    def __len__(self):
        raise AssertionError("unexpected length check")

    def __iter__(self):
        return iter([7, 8, 9])


cases = [
    [1],
    (1, 2),
    [True],
    (True, False),
    [[[1, 2, 3]], [[2, 3, 4]]],
    [[0.5, 0.25], [-0.0, 0.0]],
    [(1, 2), (3, 4)],
    [[1], [2]],
    [[[1], [2]], [(3,), (4,)]],
    [[1, 2], (3, 4)],
    [10.0, 1.0e-310, -1.0e-40, -0.0, 1.0e-39],
    [1e-40, 1e-42],
    [1e300, 0.0],
    [float(np.finfo(np.float32).max), -1.0],
    [float("nan"), float("inf")],
    [-(2**31), 2**31 - 1],
    [Int(1), Int(2)],
    OddList([1, 2]),
    OddTuple((1, 2)),
    [OddList(), OddList()],
    [1, None],
    [[1, 2], None],
    [1, 2.5],
    [True, 1],
    [[1, 2], [3]],
    [[[1, 2]], [[3, 4, 5]]],
    [],
    [[]],
    [[], []],
    ["a", "bcd"],
    [b"a", b"bcd"],
    [{"a": [1, 2]}, {"a": [3, 4]}],
    [np.int64(1), np.int64(2)],
    [np.arange(2), np.arange(2)],
    [1, [2, 3]],
    np.array([[1, 2], [3, 4]], dtype=object),
    np.array([[1, 2], [3]], dtype=object),
]
for n in [
    2**31 - 1,
    2**31,
    -(2**31) - 1,
    2**40,
    2**63 - 1,
    2**63 + 1,
    -(2**63) - 1,
    2**64,
    2**100,
]:
    cases.extend([[1, n], [n, 1], [n, n], [[1, 2], [3, n]]])
# Ensure the JAX threshold and both sides of it are exercised.
for count in (15, 16, 17, 64):
    cases.extend(
        [
            list(range(count)),
            tuple(bool(i % 2) for i in range(count)),
            [i / 7.0 for i in range(count)],
            [(i + 1) / 7.0 for i in range(count)],
        ]
    )
cases.extend(
    [
        [[1, 2, 3, 4]] * 4,
        [[-0.0, 0.0, 1e-40, -1e-39]] * 4,
        [(-(2**31), 2**31 - 1)] * 8,
        [[True, False]] * 8,
        [[[1, 2], [3, 4]]] * 4,
        [[float(np.finfo(np.float32).max), -1.0]] * 8,
        [float("nan"), float("inf")] * 8,
        [1, 2**31] * 8,
        [1, 2**63 + 1] * 8,
        [list(range(16)), list(range(17))],
        [list(range(16)), [1.0] * 16],
        [list(range(16)), None],
        [list(range(16)), tuple(range(16))],
        [list(range(16)), [2**63] * 16],
    ]
)
total = 0
diffs = 0
for kw in [{}] + kwargs:
    old, new = Old(**kw), New(**kw)
    for x in (
        cases
        if not kw
        else [
            list(range(16)),
            [[-0.0, 1.5]] * 8,
            [1, 2**40] * 8,
            [1, 2**63 + 1] * 8,
            [1, 2],
            [1, 2**40],
            [1, 2**63 + 1],
            [[1, 2], [3, 40]],
            [True, False],
            [[0.5, 1.5]],
            [1, None],
            [1, 2.5],
        ]
    ):
        a, b = run(old, x), run(new, x)
        total += 1
        if a != b:
            print(
                "DIFF", backend, kw, repr(x), repr(a)[:500], repr(b)[:500], flush=True
            )
            diffs += 1
if not args.outputs_only:
    for count in (15, 16, 17):

        class Counter(New):
            calls = 0

            def _tensorize(self, value):
                self.calls += 1
                return super()._tensorize(value)

        counter = Counter()
        counter.recursive_tensorize(list(range(count)))
        expected = count if backend.startswith("jax") and count < 16 else 1
        assert counter.calls == expected, (count, counter.calls, expected)
print(backend, "cases", total, "differences", diffs, flush=True)
assert diffs == 0
