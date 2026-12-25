# Verification: hf-datasets-formatters

Independent check, 2026-12-24 23:37 UTC onward. VERIFIED = fetched or run by the verifier. GitHub pages were read through a summarising fetcher; private or unpushed work is invisible.

**Verdict: confirmed, with a lower score (51 instead of 58).** The slowdown, root cause and availability hold. Impact, demand and policy certainty were somewhat generous.

## Availability: available, with a real race (VERIFIED)
- #9386 is merged, unassigned, and has no reply to lhoestq's "I wonder if we can do the same for numpy/jax/tf too". Issue #9363 is closed and unassigned.
- `main` is still adb6f8c. The newest commit in `src/datasets/formatting` is #9386.
- New searches: PRs created since Dec 23 (11), PRs updated since Dec 22 (25 of 32 seen), issues since Dec 15 (12), "formatter" (first 25 of 52), "per-element / np_formatter / jax_formatter / tf_formatter" (25 of 26), open "tensorize / formatter performance speed" (10), "with_format IterableDataset numpy/jax/tensorflow" (4), PRs by lhoestq and tongping. Nothing competes.
- Public fork of suraajsamanta: only `main` and the merged torch branch. `jinsunghub/datasets/branches/all` returned 404, so no public fork was visible there.
- jinsunghub asked on Dec 17 whether #9363 should cover these formatters. The project does not honour claim comments, but this person is a likely competitor.

## Evidence: holds
- Dossier microbenchmark re-run (NumPy): identical call counts (512, 8,192, 12,288 to 1). Minimum for 3x64x64: 28.8 to 0.66 ms on a busier machine.
- The dossier's streaming script feeds in-memory rows through `from_generator`. I checked the real path, `load_dataset(streaming=True).take(n).map(tokenize).with_format(fmt)`:

| Format | Rows | `_tensorize` calls, main | prototype |
|---|---|---|---|
| numpy | 200 | 162,639 | 600 |
| jax | 50 | 40,467 | 150 |
| tensorflow | 50 | 40,467 | 150 |

- Without `map`, the same dataset makes only 2 calls per row on both trees. The problem needs a step that yields Python lists.
- Dossier streaming script re-run, two interleaved rounds, load 21-23 on 4 vCPUs (indicative only): NumPy 500 rows 2.43 / 3.01 s on main, 0.66 / 0.92 s on prototype. TF 100 rows 2.43 / 1.84 s on main, 0.18 / 0.35 s on prototype. JAX end-to-end timing was not repeated with this script.
- Edge cases, main vs prototype: NumPy identical; TF differs in two error messages; JAX changes weak_type on every uniform int/float list and also changes OverflowError wording. 30 extra NumPy dtype/kwarg cases were identical.

### Limits
- Network time is excluded from the dossier's end-to-end ratios. Its NumPy saving is about 1.75 ms per 512-token-capped row, so slow network or heavier preprocessing shrinks the ratio. My single real-streaming NumPy runs were 3.07 s vs 2.74 s, network and first-run effects included.
- One prototype TF real-streaming run took 88 s on its first pipeline. The interleaved in-memory re-runs did not show a slowdown; the cause was not isolated (first use/network/load are candidates).
- Test suites were not re-run. The moved torch helper is still untested (torch not installed). Windows/NumPy 1.x was not run.

## Maintainer interest: real but soft
- One "I wonder" remark, with no issue, scope or priority.
- On Dec 23 lhoestq asked #9197 to implement `_iter_arrow` for rename/remove. His preferred direction elsewhere is to keep data in Arrow (also #9353, #6637), which bypasses this path. Python `map` output still hits it.
- No NumPy/JAX/TF user report was found. #9363 and #6637 are torch reports.
- #7961 confirms he reverted a torch-formatter optimisation, partly because he assumed it was AI-generated and hard to review for edge cases.

## Policy: no exclusion, but the first step is less settled than stated
- CONTRIBUTING.md: "when in doubt, start with an issue"; "If nobody has reported the problem yet and the change is not trivial, open an issue first". AGENTS.md describes standalone PRs as "short changes with real impact".
- Three backends, a moved helper, backend guards and a JAX semantic change are hard to call trivial. NumPy-only fits the standalone route much better.
- `use_with_numpy.mdx`, `use_with_jax.mdx` and `use_with_tensorflow.mdx` contain no IterableDataset example; `stream.mdx` shows only `with_format("torch")`. There is therefore no documented workflow for these formats to cite. The human needs a run on a real dataset and an honest account of how the problem was found.

## Scores
| Criterion | Dossier | Verifier | Why |
|---|---|---|---|
| Impact | 7 | 6 | Non-default format plus streaming plus a list-producing step |
| Benefit | 12 | 11 | Large and repeated, but in-memory input flatters the end-to-end ratio |
| Depth | 4 | 3 | Extends an existing helper with dtype guards |
| Demand | 9 | 8 | Explicit remark, no agreed direction |
| Reproducibility | 10 | 10 | Deterministic counts reproduced |
| Feasibility | 10 | 9 | CPU only; three backends and untested Windows/torch |
| Ownership | 3 | 2 | One-off in a repo whose maintainers prefer to write changes themselves |
| GSoC | 1 | 1 | Not re-checked |
| Portfolio | 3 | 3 | |
| Reviewability | 3 | 2 | JAX semantics and three sets of guards |
| Subtotal | 62 | 55 | |
| Compatibility (JAX weak_type) | -2 | -2 | |
| Race | -2 | -2 | |
| Total | 58 | 51 | |
