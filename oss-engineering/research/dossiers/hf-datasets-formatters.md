# hf-datasets-formatters: uniform nested-list fast path for the NumPy / JAX / TF formatters

Checked 2026-12-24 22:46-23:00 UTC. Labels: VERIFIED (fetched or read this session), MEASURED (run here), INFERRED, HYPOTHESIS, UNVERIFIED.
GitHub pages were read through a summarising fetcher, so PR/issue text is a paraphrase unless quoted. Repository files were read raw.

## Bottom line
- The work is open, maintainer-prompted, small and fully reproducible on this machine. No competing PR was found.
- It is not a copy-paste of #9386. Each backend has its own trap: NumPy promotes some big ints to float64, TF promotes mixed int32/int64, JAX changes `weak_type` (unavoidable with public APIs as far as I found).
- A prototype (13 new lines, plus moving #9386's 20-line helper to the base class) kept NumPy output identical on all 69 probed cases, and TF identical apart from the wording of two error messages. The comparison covers type, dtype, shape and the first three values of short inputs.
- It is a good first contribution, not a flagship: low technical depth, one-off, no verified GSoC route.

## 1. Status today
| Field | Value | Label |
|---|---|---|
| Repository | huggingface/datasets, branch `main` | VERIFIED |
| Exact URL | https://github.com/huggingface/datasets/pull/9386 (merged PR; the ask is in its approving review). No issue exists for the follow-up | VERIFIED |
| Parent issue | https://github.com/huggingface/datasets/issues/9363, opened by tongping Dec 17, closed Dec 23 by #9386. Torch only | VERIFIED |
| The ask | lhoestq, approving on Dec 23: "Lgtm ! I wonder if we can do the same for numpy/jax/tf too." | VERIFIED |
| Assignees | none on #9386 or #9363 | VERIFIED |
| Claims | jinsunghub (Dec 17, #9363) said they wanted to work on the issue and asked whether to cover the NumPy/TF/JAX formatters. No reply was seen, and that account has 0 PRs in the repo | VERIFIED |
| #9386 author | suraajsamanta has only #9386; no stated intent to continue | VERIFIED |

The ask is a musing in a review, not an agreed design. Treat it as real interest, not a commitment.

PR searches (all on github.com/huggingface/datasets/pulls):
- `9386` and `9363`: only #9386.
- `recursive_tensorize`: #9386, and #5852 (2023).
- `tensorize created:>2026-12-10`: only #9386. `formatter nested lists fast path`: only #9386.
- `NumpyFormatter`: 11 PRs, none about this. `JaxFormatter` open: #8445 (temporal/decimal columns). `numpy jax tf`, open since Nov 1: #9049.
- `author:jinsunghub`: none. `author:suraajsamanta`: #9386 only.
- The 10 open PRs created since Dec 23: none related.
- Limits: search indexes titles/bodies/comments, not diffs, and an unpushed local branch is invisible. The review comment is one day old.

Commit history of `src/datasets/formatting`: newest commit is #9386, then #8665 (Oct 5), #8352 (Jul 23). No indirect fix. VERIFIED.

Adjacent open PRs that touch nearby lines (merge-conflict risk, not competition):
- #8519, #8504, #8501, #8470, #8562: NumPy scalar/duration/empty-column dtypes. #8519 edits `_tensorize` and `_recursive_tensorize` in `np_formatter.py` (VERIFIED); the others by title only.
- #9049: bulk `to_numpy` in `NumpyArrowExtractor`, a different path (Arrow columns, not Python lists).
- #8876: faster IterableDataset iteration for the Python format only. #8639: docs and tests for formatter dtype coercion.

## 2. Policy
Sources: `CONTRIBUTING.md` and `AGENTS.md` at the pinned SHA (https://raw.githubusercontent.com/huggingface/datasets/main/CONTRIBUTING.md, .../AGENTS.md). VERIFIED.
- AI: "You do not need to disclose whether you used AI to help write a contribution, and using AI to help write code is fine. What matters is that you understand and can explain everything you submit." Class: **permissive with accountability**.
- "never claim testing or verification you did not do."
- "**Issues and pull requests that originate only from a static analysis of the codebase are not welcome.**"
- "In practice, **we prefer to implement most code changes ourselves**."
- Standalone PRs: "a short change with real impact"; "for a performance improvement, before and after numbers on a realistic workload". But also: "If nobody has reported the problem yet and the change is not trivial, open an issue first."
- AGENTS.md: "(a real dataset or documented workflow, with the hardware stated), not a microbenchmark".
- "You don't need to ask 'can I work on this?' [...] those comments add noise."
- Agents "must follow the rules" in AGENTS.md. Repeated low-quality PRs can lead to an organisation-wide block.

**First public step (human, personally):** open one short standalone PR that quotes lhoestq's review comment, states how the slowdown was met, and gives before/after numbers from a run the human did on a documented workflow.
- Do that run first, on their own machine, so the PR does not rest on code reading alone.
- Do not post a claim comment on #9386 or #9363.
- Alternative if they want scope agreed: open an issue. Then the PR must wait for a maintainer to approve that issue. The two rules above pull in different directions; the PR route is my reading (INFERRED), justified by the existing maintainer comment and the small diff.

An AI assistant may help write code, tests and benchmarks. It may not post, claim tests it did not run, or be the only one who understands the diff.

Precedent worth reading: #7961 reverted torch-formatter optimisation #7787, because it ignored the torch kwargs that carry `device`. lhoestq added that he assumed it was AI-generated, which made it hard to review for edge cases (VERIFIED, paraphrase). This is the same code area and the same reviewer.

## 3. Reproduction
Pinned: `adb6f8cb62607f6f13440a474a4b02877f81fc72` (5.2.1.dev0). Python 3.13.18, NumPy 2.5.5, pyarrow 27.0.0, JAX 0.12.2 (CPU), TensorFlow-CPU 2.22.1, transformers 5.27.1. Xeon 2.10 GHz, 4 vCPU shared VM.
Scripts: `/home/user/Oss/oss-engineering/investigations/hf-datasets-formatters/` (README has exact commands).
"Prototype" is `prototype.diff` applied to a copy of the tree. The upstream clone was not modified.

**Noise caveat.** Load average rose from 7.8 to 11.3 on 4 vCPUs during the microbenchmarks. Timings are indicative; call counts are exact.

Deterministic evidence, `_tensorize` calls per value (MEASURED, same on all three backends):
| Input | main | prototype |
|---|---|---|
| 512 tokens | 512 | 1 |
| 8,192 tokens | 8,192 | 1 |
| 3x64x64 ints | 12,288 (+196 `_consolidate`) | 1 (+0) |
| ragged, 8 lists of ~64 | 508 | 8 |
| mixed int/float, 512 strings | 512 | 512 (unchanged) |

Minimum time per value (MEASURED):
| Backend | Input | main ms | prototype ms | ratio |
|---|---|---|---|---|
| NumPy | 512 tokens | 0.712 | 0.030 | 23x |
| NumPy | 3x64x64 | 17.68 | 0.658 | 27x |
| JAX | 512 tokens | 11.58 | 0.535 | 22x |
| JAX | 3x64x64 | 380.8 | 15.49 | 25x |
| TF | 512 tokens | 3.55 | 0.117 | 30x |
| TF | 3x64x64 | 164.0 | 2.17 | 76x |

- NumPy on main scales linearly: 0.178, 0.712, 2.85, 11.6 ms for 128, 512, 2,048, 8,192 tokens.
- Inputs that miss the fast path: NumPy mixed list 0.610 vs 0.615 ms, strings 0.225 vs 0.225 ms. No visible regression. TF strings first read 7.8 vs 16.1 ms; three interleaved re-runs gave 7.2/7.9/10.9 ms on main and 8.2/7.5/8.0 ms on the prototype, so that gap was machine load.
- Length-1 and length-4 lists were not slower at the minimum except JAX length 1 (0.051 vs 0.058 ms, within noise).

Realistic workload (MEASURED): IMDB rows held in memory, `IterableDataset.map` with the distilbert tokenizer (batched, max_length 512), `with_format`, iterate. Best of 3:
| Format | Rows | no format (main) | main | prototype |
|---|---|---|---|---|
| numpy | 1,000 | 1.12 s | 3.24 s | 1.49 s |
| jax | 100 | 0.129 s | 4.59 s | 0.280 s |
| tf | 200 | 0.197 s | 3.08 s | 0.278 s |

The first wave's 17.98 ms per 3x64x64 example on NumPy is consistent with my 17.68 ms. Its "0.12 ms" is the map-only cost (its own table), not an achievable formatter time: the guarded fast path costs about 0.66 ms.

Tests (MEASURED): `tests/test_formatting.py`, same result on main and prototype: 30 passed / 27 skipped in the JAX venv; 33 passed / 1 failed / 23 skipped in the TF venv. The failure is a missing `torchcodec`, on both trees. A `-k "format or numpy or jax or batch"` subset of `tests/test_iterable_dataset.py`: 218 passed / 36 skipped on both. The full suite was not run, and torch was not installed, so the relocated torch helper is untested.

## 4. Root cause
- `np_formatter.py:98`, `jax_formatter.py:149`, `tf_formatter.py:104`: for any list/tuple, `_recursive_tensorize` calls itself on every element and then `_consolidate`s at every level.
- Each scalar therefore pays for `map_nested`, `_recursive_tensorize`, `_tensorize` (with PIL/torchvision checks) and an array allocation. Then `_consolidate` type/shape/dtype-checks all of them and stacks.
- Lists reach it from `iterable_dataset.py:2681-2693` (`FormattedExamplesIterable`, non-Arrow source), `:1594-1620` (`map` on a formatted dataset) and `:3195-3213` (`.iter(batch_size)`).
- Arrow-backed data arrives as ndarrays and skips this, so map-style `Dataset` is mostly unaffected.
- Confidence: **high**. Call counts match element counts exactly, and removing the recursion removes the cost. It would be falsified if the prototype left the end-to-end gap in place. It does not.

What #9386 does: `_get_uniform_primitive_spec` returns `(shape, type)` only if the list is non-empty, every leaf has exactly type `int`, `float` or `bool`, all siblings have the same container type, and shapes match. Then it calls `torch.tensor` once.

## Edge cases (MEASURED on main vs a bare whole-list conversion)
Full output: `edge_cases_main_output.txt`.
| Input | NumPy now | bare `np.asarray` | Covered by the #9386 guard? |
|---|---|---|---|
| uniform int / float / bool / tuple / NaN / uint64-only | same | same | yes |
| `[1, 2.5]`, `[True, 1]` | object array | float64 / int64 | yes |
| ragged, depth mix, `[[1,2], None]` | object array | ValueError | yes |
| `[]`, `[[]]` | object | float64 | yes |
| `[1, None]` | object array holding a 0-d int64 array and None | object array of raw values | yes |
| strings, bytes | object | `<U3` / `S3` | yes |
| list of dicts | dicts with arrays | dicts with raw lists | yes |
| **`[1, 2**63]`** | object, exact | **float64, precision lost** | **no** |
| **`[1, 2**64]`** | object of 0-d arrays | object of raw ints | **no** |
| **`dtype=str` kwarg, different widths** | nested object arrays | one `<U` array | **no** |

- NumPy 1.26.4 with pyarrow 24: main and prototype also gave identical output on the same table.
- **NumPy trap:** converting to an ndarray first and calling `_tensorize` on it is wrong. `_tensorize` casts floating ndarrays to float32, whereas Python float lists give float64 today.
- **TF trap:** `[1, 2**40]` is a Python list of int32 and int64 tensors today; a bare call gives one int64 tensor. Values above float32 range raise ValueError either way.
- **JAX trap 1, `weak_type`:** after `map`, main yields weakly typed int32/float32 arrays. `jnp.array(list)` is strongly typed. This matters: weak int32 + uint8 gives uint8, strong gives int32; weak float32 + bfloat16 gives bfloat16, strong gives float32. Map-style and Arrow-backed iterable datasets already yield strong arrays, so the change makes behaviour consistent, but it must be declared.
- **JAX trap 2:** `jnp.array(np.asarray(list))` is about 16x faster than `jnp.array(list)` (0.054 vs 0.88 ms for 512 ints), but `[1, 2**40]` silently became `[1, 0]` instead of raising OverflowError. It would also need explicit float dtype handling when x64 is enabled.
- **JAX device:** on main, `JaxFormatter(device="cpu:1")` on a nested list returned an array on device 0, because `jnp.stack` runs outside `default_device`. The fast path returns device 1. `IterableDataset.with_format` takes no `device`, so this path is not publicly reachable that way.
- **Separate defect seen while testing:** map-style `Dataset` with a nested-list column and `with_format("jax", device="cpu:1")` puts rows and batches on device 0, on main and on the prototype. Needs two or more devices. It was found by testing here, not in real use, so the project's rules discourage filing it as is.

## 5. Design options
- **A, minimal (recommended):** move the #9386 helper to `TensorFormatter`, call `self._tensorize(list)` once, and add a small result check per backend: NumPy dtype must equal `np.dtype(leaf type)`, TF must not have inferred int64. Expected 20-75x per value, about 2-16x end to end on the workload above. Risk: JAX `weak_type`.
  - Could start with NumPy only, with JAX and TF as a follow-up. The maintainer named all three, so one PR is reasonable if the JAX change is stated up front.
- **B, broader:** A plus an ndarray detour for JAX with a range check and explicit dtypes, and a TF string fast path. More speed, more edge cases.
- **C, architectural:** keep Arrow/ndarray data through `map` on IterableDataset so the formatter never sees lists. Largest benefit, but a design decision for maintainers. Not appropriate here.

What could regress: lists that pass the guard scan and then fall back (large uint64 columns, TF int64 columns, late type mismatch). They pay for the scan plus one discarded conversion on top of today's cost.

## 6. Benchmark strategy
- The project's `benchmarks/benchmark_iterating.py` times map-style `Dataset` only, so it does not exercise this path. Report it only as a no-regression check. PR #6463 is titled "Disable benchmarks in PRs".
- Expected by the maintainer (from #9386 and AGENTS.md): before/after on a documented workflow with hardware stated, plus call counts. Use `bench_streaming_tokenize.py` on an idle machine, five or more runs, for each backend changed.
- Show one no-regression line for mixed, ragged and string lists.

## 7. Correctness risks and tests
Invariants: identical values, shapes, dtypes and container types for everything except JAX `weak_type`; formatter kwargs honoured (`dtype`, `device`); fresh, writable arrays; ragged/None/mixed/empty fall back unchanged.
- Existing: `test_formatting.py` lines 285-, 479-, 574- (NumPy/TF/JAX formatter), 986 (TF dtypes), 1050-1076 (iterable arrays), 1080-1148 (#9386 tests to mirror).
- Needed: a call-count test and an edge-case test per backend; an `IterableDataset.map(...).with_format(...)` test; `[1, 2**63]` for NumPy; `[1, 2**40]` for TF; `dtype` kwarg.
- CI covers Linux and Windows. On NumPy 1.x for Windows the default int is int32. The dtype check is meant to handle that, but it is INFERRED, not run.

## 8. People and process
- No CODEOWNERS file. No PR template. lhoestq reviewed and merged every sampled PR below. VERIFIED.
| PR | Opened | First lhoestq response | Outcome |
|---|---|---|---|
| #9386 | Dec 22 | Dec 23 (1 day) | merged Dec 23 |
| #9379 | Dec 20 | Dec 23 (3 days) | merged Dec 23 |
| #9365 | Dec 17 | Dec 23 (6 days) | merged Dec 23 |
| #8665 (formatter dtypes) | Sep 22 | Oct 5 (13 days) | merged Oct 5 |
| #8318 (vectorised perf) | Jul 10 | Jul 28 (18 days) | merged Sep 28 |
| #8641 (ArrayXD perf) | Sep 17 | Nov 17 (61 days) | merged Nov 17 |

Median of these six is 9.5 days. The sample is biased: it is merged PRs only, and three landed in one Dec 23 batch. Counter-examples with no maintainer review: #9192 (Nov 27), #9049 (Nov 15), #8876 (Oct 22). 834 PRs are open.
- No CLA or DCO text in CONTRIBUTING.md or AGENTS.md. Run `make style` and `make quality`; keep the diff minimal.

## 9. Effort, hardware, GSoC
- About 1.5-3 human days, including understanding dtype rules on three backends and running their own benchmark (INFERRED). NumPy only: about 1 day.
- Hardware: any CPU laptop. No GPU.
- GSoC: Hugging Face is not in the 2026 organisation list (183 organisations, https://summerofcode.withgoogle.com/api/program/2026/organizations/; VERIFIED), and the first-wave report found none for 2024-2026. A "Hugging Science" GSoC 2026 guidance page exists (https://hugging-science-google-summer-of-code.static.hf.space/index.html) with an idea on scientific data loading, but it does not say it was accepted and does not name this library. No 2027 information found.

## 10. Why it might be rejected
1. lhoestq may do it himself in an hour; the project says it prefers that.
2. jinsunghub, suraajsamanta or anyone reading #9386 may open it first.
3. It could look like another AI-written formatter tweak. #7787 was reverted in this code by the same maintainer.
4. The JAX `weak_type` change could be called a breaking change.
5. Few users stream to JAX or TF; three backends of guards for that may seem too much code.
6. Without a real workload it fails the static-analysis rule.
7. It could sit unreviewed among 834 open PRs.

## Proposed score
| Criterion | Score | Reason |
|---|---|---|
| Impact | 7/18 | Popular library, but a non-default format on a non-Arrow streaming path |
| Benefit | 12/15 | Measured end to end on three backends; noisy machine |
| Depth | 4/12 | A guard plus dtype semantics |
| Demand | 9/12 | Explicit maintainer remark, no agreed design |
| Reproducibility | 10/10 | Deterministic call counts |
| Feasibility | 10/10 | CPU only, prototype passes the tests that ran |
| Ownership | 3/8 | One-off, crowded repo |
| GSoC | 1/7 | No verified route |
| Portfolio | 3/5 | Clear before/after story |
| Reviewability | 3/3 | Small diff |
| **Subtotal** | **62** | |
| Penalty: compatibility risk | -2 | JAX `weak_type` changes promotion results |
| Penalty: race | -2 | One-day-old public hint, no reservation possible |
| **Total** | **58** | |

Confidence: **high** on cause, benefit and edge cases; **medium** on acceptance.
