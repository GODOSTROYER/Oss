# Streamed weights and IDs on Datasets PR 9426

**Ready for owner review as feedback on [suraajsamanta’s PR 9426](https://github.com/huggingface/datasets/pull/9426).**
The [two tests](regression.diff) exercise `IterableDataset.from_generator`
and `with_format`. Both pass on the
[common base](https://github.com/huggingface/datasets/tree/adb6f8cb62607f6f13440a474a4b02877f81fc72)
and on [main as checked on 30 December](https://github.com/huggingface/datasets/tree/5ab545f9b35dfd85413b17870f54bbf70d357ba6).
Both fail on [9426 at 3381d7f](https://github.com/huggingface/datasets/tree/3381d7f0cc49cb126295f0fa2ee48d9b3a2be945).
The [project guidance](https://github.com/huggingface/datasets/blob/5ab545f9b35dfd85413b17870f54bbf70d357ba6/AGENTS.md)
asks for concrete suggestions on an existing PR. Keep the
[standalone optimization](../change.diff) for comparison. No comment or PR was posted.

## Suggested inline feedback

**[JAX conversion](https://github.com/huggingface/datasets/blob/3381d7f0cc49cb126295f0fa2ee48d9b3a2be945/src/datasets/formatting/jax_formatter.py#L150)**
— I streamed Python float weights with `with_format("jax")` and multiplied
them by float16 losses. The product used to stay float16. Converting the
whole list here drops weak typing, widening the product to float32 or
float64 in x64 mode. Could we preserve the scalar promotion rule and test
the product dtype?

**[TensorFlow conversion](https://github.com/huggingface/datasets/blob/3381d7f0cc49cb126295f0fa2ee48d9b3a2be945/src/datasets/formatting/tf_formatter.py#L105)**
— With `with_format("tf")`, a row with `ids=[1, 2**31]` changes from a list
of int32 and int64 scalars to one int64 tensor. That changes the structure
seen by `tf.nest`. Could we keep the scalar path when values cross the
int32 boundary?

## What the checks show

The [follow-up patch](compatibility.diff) applies **only to the PR head**.
It guards explicit array options and nonstandard containers, uses the
original path for non-default JAX devices and uses a scalar type template
for numeric JAX arrays. It conservatively skips batching JAX and TensorFlow
integers outside int32 and floats outside the normal float32 range, including
zero. This can leave zero-padded float lists on the slower path. An earlier
trial skipped the device guard and moved a Boolean result from CPU 0 to CPU 1.
The final check compares placement with the base, including its existing
behavior when a device is requested.

| Comparison against the common base | NumPy | JAX | JAX x64 | TensorFlow |
|---|---:|---:|---:|---:|
| [0xtoward’s PR 9416](https://github.com/huggingface/datasets/pull/9416) at [d2ae65c](https://github.com/huggingface/datasets/tree/d2ae65c5922a610f96c3e5832446a8d75103e78f) | 0/199 | — | — | — |
| PR 9426 | 12/199 | 98/163 | 98/163 | 26/151 |
| PR 9426 plus the follow-up | 0/199 | 0/163 | 0/163 | 0/151 |

Each cell counts differences over inputs and settings. The
[comparison](../equivalence.py) checks values, shapes, types, array flags,
JAX placement and weak typing, warnings and exception text. Some differences
are message wording or storage order. The two tests above isolate changes
visible to callers. The comparison loads the base formatter and the tested
formatter together. The full module tests use separate processes per tree.

[Module results](results.log) cover six source trees. `our` is the original
local patch on the common base. `follow` adds only the follow-up to PR 9426.
Every tree gets both regression tests. All three of PR 9416’s added NumPy
tests passed across the three runs. Its output comparison covered NumPy only.
With the follow-up, the formatter module passed 35 tests with 30 skips per
JAX mode and 52 with 13 skips in the TensorFlow environment. Optional backend
coverage overlaps. The JAX result was also reproduced in both modes on
0.4.38 using the focused tests. These are CPU checks on local fixtures.
Accelerators and throughput of the follow-up were not measured. AI assistance
was used for this review, the tests and the proposed changes.

## Replay

From this directory, check the [saved logs](evidence.zip) offline with Python
3.10 or newer. They retain the pytest results and failure details, as well as
the formatter comparison rows. Machine-specific startup lines and traceback
paths were omitted.

```bash
set -euo pipefail
python3 -B check.py | cmp - results.log
```

For a live run, use an absolute scratch directory `OUT` and the `PY` and `TF`
interpreters from [the case replay](../README.md#replay). The script fetches
four exact revisions and creates six independent worktrees. It requires
the named tests to run and the expected failures on 9426 to be present.
Set `DATASETS_GIT` to a trusted repository containing the commits to reuse
local Git objects. Omit `JAX_OLD` to skip the older JAX checks.

```bash
set -euo pipefail
export OUT PY TF
export JAX_OLD="$(mktemp -d "$OUT/older.XXXXXXXX")"
uv pip install --python "$PY" --target "$JAX_OLD" --no-deps jax==0.4.38 jaxlib==0.4.38
bash replay.sh
```
