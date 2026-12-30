# Datasets · Convert uniform Python lists in one formatter call

**[Review feedback and two regression tests](review-9426/)** · [Original comparison](change.diff) · [Checks](checks.zip) · [NumPy and JAX samples](measurements.json) · [TensorFlow samples](tf-measurements.json) · [Investigation](../../research/dossiers/hf-datasets-formatters.md)

**Source** · huggingface/datasets [adb6f8cb62607f6f13440a474a4b02877f81fc72](https://github.com/huggingface/datasets/tree/adb6f8cb62607f6f13440a474a4b02877f81fc72)

## Recommended review

Start with the [public API tests and compatibility checks](review-9426/).
They isolate changes in JAX numeric promotion and the TensorFlow structure
of mixed-width IDs on PR 9426. Both regressions reproduce on the PR and
pass on main. The proposed follow-up to that PR matches all 676 comparison
cases. The original optimization below remains a separate experiment.

## Draft for discussion

**Batch uniform list conversion in the NumPy, JAX and TensorFlow formatters**

An iterable dataset can yield two 256-element lists per example after a batched
map. Recursively converting every token and mask entry invokes
`_tensorize` 512 times on scalar values. Reuse the shape check from [the earlier Torch change](https://github.com/huggingface/datasets/pull/9386)
and convert each qualifying list once. Keep Torch's checks unchanged. The other
backends use stricter checks for built-in containers, exact leaf types and numeric
ranges. Explicit array conversion options such as `dtype`, unsupported values
and irregular containers retain recursive handling. JAX keeps the weak typing of stacked Python scalars
and takes the new path only for 16 or more elements.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

| Run | Passed | Skipped | Scope |
|---|---:|---:|---|
| NumPy and JAX | 34 | 29 | Formatter module |
| JAX, x64 enabled | 8 | 2 | Selected formatter tests |
| NumPy and JAX | 218 | 36 | Selected iterable dataset tests |
| TensorFlow and CPU Torch | 51 | 12 | Formatter module in a second environment |

The rows overlap. Optional backends differ between environments. Ruff accepted
the eight formatting and test files. [Equivalence checks](equivalence.py)
matched **676** inputs and configurations across NumPy (199), JAX (163),
JAX x64 (163) and TensorFlow (151). The comparison checks result type, dtype,
shape, values, warnings, exceptions and relevant flags. It caught a TensorFlow
difference for tiny floats and negative zero during development. Both now use
the scalar fallback. This also excludes positive float zero.

The [probe](probe.py) streams 12 paragraphs from the project's own guide,
encodes UTF-8 bytes locally and produces two padded lists per row. Each
measurement synchronizes backend results and checks values. Median process CPU
per row fell from 2,476 to 233 µs for NumPy, 62,130 to 4,639 µs for JAX and
12,780 to 614 µs for TensorFlow. All six pairs improved on each of those inputs.
The JAX four-item and mixed-type controls took more CPU in four pairs each.
The NumPy string control had a 20× outlier. The Python-only stream also varied
substantially. Treat small differences as unresolved.

**Owner decision.** [PR 9426](https://github.com/huggingface/datasets/pull/9426)
by suraajsamanta covers all three formatters. [PR 9416](https://github.com/huggingface/datasets/pull/9416)
by 0xtoward overlaps NumPy and also handles object arrays. Use this harness
to compare edge cases before offering additional tests. Avoid a duplicate
implementation. Confirm weak typing on the supported JAX
versions and on accelerators. These are local CPU examples. They exclude
training, real tokenizer throughput, downloads and device transfer.

The figures above describe the original local proposal. See the [new
comparison](review-9426/results.log) for executed checks against each PR.

## Replay

To compare another reviewed implementation, set `PYTHONPATH` to its `src`
directory and add `--outputs-only` to each applicable equivalence command.
For NumPy the command is
`PYTHONPATH="$OTHER/src" "$PY" "$CASE/equivalence.py" numpy "$BASE" --outputs-only`.
This keeps the result, warning and exception checks, including lengths 15, 16
and 17. It skips only the expected `_tensorize` call counts specific to the
local change. Omit that flag for the checks below. The local comparison passed
all 676 cases in both modes. Those are two runs over the same inputs.

Follow the [checkout instructions](../README.md#replay). Provide absolute
`PY` and `TF` paths to two interpreters with the project's test dependencies.
Both runs used Python 3.12.14, Datasets 5.2.0 dependencies, NumPy 2.5.5,
PyArrow 27.0.0, pandas 3.1.2, pytest 9.2.0 and local Datasets sources.
`PY` used JAX and jaxlib 0.12.2. `TF` used tensorflow-cpu 2.21.0,
torch 2.10.0+cpu and torchcodec 0.10.0. Both environments were CPU-only.

```bash
cd "$AFTER"
export PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
args=(-m pytest -q -o addopts= -p pytest_mock -p pytest_asyncio.plugin)
"$PY" "${args[@]}" tests/test_formatting.py
JAX_ENABLE_X64=1 JAX_NUM_CPU_DEVICES=2 "$PY" "${args[@]}" tests/test_formatting.py \
  -k 'jax or map_nested_python_lists_single_tensor_call'
"$PY" "${args[@]}" tests/test_iterable_dataset.py -k 'format or numpy or jax or batch'
for mode in numpy jax jax64; do
    XLA_FLAGS=--xla_force_host_platform_device_count=2 "$PY" "$CASE/equivalence.py" "$mode" "$BASE"
done
export TF_NUM_INTRAOP_THREADS=1 TF_NUM_INTEROP_THREADS=1 TF_CPP_MIN_LOG_LEVEL=2 CUDA_VISIBLE_DEVICES=-1
"$TF" "${args[@]}" tests/test_formatting.py
"$TF" "$CASE/equivalence.py" tf "$BASE"
"$PY" "$CASE/../paired.py" "$OUT/datasets.json" \
  "env PYTHONPATH=$BASE/src $PY $CASE/probe.py" \
  "env PYTHONPATH=$AFTER/src $PY $CASE/probe.py" --cpu 3
"$TF" "$CASE/../paired.py" "$OUT/datasets-tf.json" \
  "env PYTHONPATH=$BASE/src $TF $CASE/probe.py --tensorflow-only" \
  "env PYTHONPATH=$AFTER/src $TF $CASE/probe.py --tensorflow-only" --cpu 4
```
