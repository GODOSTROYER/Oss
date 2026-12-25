# Verification notes: dagster-34675

Checked 2026-12-25, 00:00 to about 00:10 UTC. Upstream `master` was still `23a6e44cd7c661708ba69044b86fc8af59edff3a` (`git ls-remote`).

**Verdict: weakened.** The bug, root cause and availability hold. The dossier missed an open draft PR stack that would shrink its headline benchmark, and it scored impact and benefit too high.

## Availability: available (VERIFIED)

- Issue #34675: no assignee, no comments, no statement from the reporter about fixing it. Only #34679 is linked.
- #34679: "Fixes #34675", open, no maintainer review. Its body does not mention deserialization.
- Blob comparison: I fetched all 588 PR heads numbered 33900 and up (open and closed) and compared two files with master.
  - `_core/definitions/freshness.py`: no head differs from master.
  - `_utils/schedules.py`: seven differ (#33952, #34431, #34469, #34549, #34559, #34612, #34672). In the six other than #33952, the diffs are elsewhere in the file. #33952 rewrites `get_smallest_cron_interval` to use batched native ticks but still samples 1000.
  - PRs below 33900 were not compared this way.
- `freshness.py` history on master: last commit 2026-05-12, typing only.

## Missed overlapping work: psavalle's stack

psavalle opened a large set of performance PRs in October to December 2026. The author listing showed 28, with none merged. Most relevant:

- https://github.com/dagster-io/dagster/pull/34478 (draft, opened 2026-11-23, no reviews): compact repository snapshot format, requested by default by the OSS gRPC client.
- https://github.com/dagster-io/dagster/pull/34481 (draft, stacked on #34478, no reviews): faster loading of very large code locations. Its description says nothing about cron or freshness.

Why it matters (read from the #34478 code, NOT run):
- `loads_compact` decodes each value-table entry once and reuses the result when `_is_shareable` is true, which covers tuples, NamedTuples and records of immutable values.
- `CronFreshnessPolicy` is a record of two strings and a `SerializableTimeDelta`, which is a NamedTuple. It qualifies.
- So identical policies in a snapshot would be validated once, and cost would scale with *distinct* policies, not with assets (INFERRED).
- The dossier's refresh benchmark gives all 200 assets the same policy. Under #34478 that case should drop from 200 checks to about 1 (INFERRED).
- It does not make option A redundant. Distinct policies, the legacy format and the once-a-minute repeat all remain. #34478 is an unreviewed draft, so it may never land.

## Evidence

Re-run with the dossier's unmodified scripts in its existing environment. Load average was 14 to 17, so times are indicative.

| Check | Result |
|---|---|
| Installed code | `schedules.py` identical to master; `freshness.py` is master plus `option_a.patch` |
| `bench_deserialize.py` (patched build) | 0.018 to 0.022 ms for every cron, 0.014 ms time window; no tick counters. Matches the option A column |
| `bench_construct.py` (check still runs on construction) | 100 constructions: 212 and 217 ms for `0 6 * * *`, 3634 and 3949 ms for `0 6,12 * * *`. That is 2.1 ms and 36 to 39 ms per check, matching the dossier's per-load cost on master |
| `leak_entries.py` (patched build) | 0 entries added, as claimed for option A |
| `show_nondeterminism.py` (patched build) | Sampler answer flips between 14 min and 1 min by date, as claimed; load no longer fails |
| `test_option_a.py` (patched build) | 3 passed |

**Not re-run**
- Anything on an unpatched build: the master deserialization column, the 200-asset refresh, and the failing-test-on-master claim. The installed environment is patched.
- I tried one command to run the refresh benchmark on extracted copies of master and of #34478's head. The session's auto-mode permission check denied it and I did not retry it another way. The 8.03 s figure and the "200 checks per refresh" count therefore rest on the dossier's own CSV.

**Root cause:** follows from the code. `__new__` calls `get_smallest_cron_interval` unconditionally, `refresh_workspace` reloads every origin, and the controller interval is 60 s. The construction timings independently confirm the size of the cost.

**Framing problems**
- The 8.03 s headline uses a multi-time cron on every asset. The daily cron, likely the common case (INFERRED), was 0.44 s per 200 assets.
- All 200 policies are identical, which the dossier does not flag as a limitation.
- `README.md` does not say that the environment was left patched. Anyone running `bench_deserialize.py` now gets option A numbers.
- No production profile exists; the dossier says so.

## Maintainer interest

- gibsondan's 2025-10-27 review on #32626, as returned by the fetcher: "The main thing that troubles me about it is that it is called every time one of these objects is instantiated". He says distinguishing code-defined from database-loaded policies "could also work". That supports option A.
- His first preference in the same review was "aiming to get the sampling path out entirely", so option A is his acceptable alternative, not the agreed design.
- He did not answer the author's follow-up proposal. The quote is 14 months old, and no maintainer has spoken on #34675 or #34679.
- No rejection or "won't fix" found. #32626 was closed by the stale bot.

## Policy

- No AI or claim policy found in `.github/CONTRIBUTING.md`, the PR template, `README.md` or `docs/docs/about/contributing.md`. No conflict.
- The first step (human comment on #34675) is right. The comment should also mention #34478.

## Scores

| Dimension | Dossier | Mine | Reason |
|---|---|---|---|
| Impact | 8 | 6 | Opt-in feature; heavy only with multi-time crons |
| Benefit | 11 | 9 | Large per-policy gain, but synthetic, with identical policies and the slower cron as headline |
| Depth | 4 | 3 | One condition plus tests |
| Demand | 9 | 8 | Explicit suggestion, but old and second choice |
| Reproducibility | 10 | 10 | |
| Feasibility | 10 | 10 | |
| Ownership | 4 | 3 | Small area, and several contributors are already active in cron code |
| GSoC | 0 | 0 | A web search found no Dagster entry |
| Portfolio | 3 | 2 | Very small change |
| Reviewability | 3 | 3 | |
| **Subtotal** | **62** | **54** | |

Penalties: -3 competing work (#34679 closes the issue, #34478 cuts the duplicate-policy cost, #33952 cuts tick cost); -2 unclear maintainer interest (no triage, long review queue). **Net 49** against the dossier's 59.

## Corrections to apply

1. Add #34478 and #34481 to related work.
2. Re-run the refresh benchmark with distinct policies and report that beside the identical-policy case.
3. Lead with the daily-cron number and give the multi-time cron as the heavy case.
4. Describe option A as the maintainer's acceptable alternative, not his preferred design.
5. Note that the environment is patched, and restore master before measuring any "before" number.
