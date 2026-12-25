# Dossier dagster-34675: cron freshness policies are re-validated on every deserialization

Last checked: 2026-12-24, 22:47 to 23:11 UTC. Upstream `master` was `23a6e44cd7c661708ba69044b86fc8af59edff3a` at both ends of that window (`git ls-remote`).
Scripts: `/home/user/Oss/oss-engineering/investigations/dagster-34675/` (README has the commands).

Labels: VERIFIED = fetched or read this session. MEASURED = run this session. INFERRED / HYPOTHESIS / UNVERIFIED as usual. GitHub pages came through a summarizing fetcher, so quotes from them are as that tool returned them; re-read the originals before quoting anyone publicly.

## Verdict

- **The bug is real, on master, and cheap to fix.** `CronFreshnessPolicy.__new__` samples up to 1000 cron ticks each time a policy is loaded from its serialized form. The daemon does that for every such policy on every workspace refresh, about once a minute.
- **The effect is large for affected deployments.** With 200 assets on cron `0 6,12 * * *`, one refresh used 8.0 s of CPU on master and 0.03 s with a one-condition change (MEASURED).
- **A maintainer suggested this direction** in October 2025, and nobody has an open PR for it.
- **It is a good first PR, not a flagship.** The fix is a few lines, only cron freshness policies benefit, and Dagster has no GSoC route that we found. External review often takes one to three months.
- **Two things could close the window:** PR #34679 will probably close the issue while leaving this cost in place, and its author is prolific.

## 1. Status today

**Issue #34675** (VERIFIED, https://github.com/dagster-io/dagster/issues/34675)
- Opened 2026-12-22 by `mart-j-b-keizer`. Open, status "Backlog", label `type: bug`, no assignee, no comments.
- The title is about memory: croniter's `TIMESTAMP_TO_DT_CACHE` grows without bound.
- The reporter does not say whether they will send a fix. They have no PRs in this repository (https://github.com/dagster-io/dagster/pulls?q=is%3Apr+author%3Amart-j-b-keizer).
- They list three fixes: bound or remove the cache; make the interval computation cacheable from a fixed start point; "Consider skipping this validation when deserializing `CronFreshnessPolicy`." The last is the subject of this dossier.
- Reported deployment: Dagster 1.13.19, 26 gRPC code locations, about 12.8k assets, about 30 cache entries per second, 2 GiB daemon limit, OOM-killed 1 to 3 times a day. The number of cron policies is not stated and there is no CPU profile.

**Related PRs** (VERIFIED)

| PR | State | Relevance |
|---|---|---|
| [#34679](https://github.com/dagster-io/dagster/pull/34679), officialpm | Open since 2026-12-22; bot review plus one non-maintainer comment | Removes the leaking cache. Changes only `croniter.py` and a test, not `freshness.py` or `schedules.py`. It has a closing reference to #34675 |
| [#32626](https://github.com/dagster-io/dagster/pull/32626), anuthebananu | Closed by the stale bot 2026-12-08, not merged | Deterministic interval calculation. gibsondan requested changes on 2025-10-27 |
| [#33952](https://github.com/dagster-io/dagster/pull/33952), sbquinlan | Open since 2026-06-23, no human review shown | Replaces croniter with a Rust package. Ticks get cheaper, but the repeated validation stays |
| [#32641](https://github.com/dagster-io/dagster/pull/32641), [#32250](https://github.com/dagster-io/dagster/pull/32250) | Merged Oct and Sep 2025 | Correctness patches to the same sampler |
| [#34549](https://github.com/dagster-io/dagster/pull/34549) | Open | Cron validity rules; possible conflict only with option B |

**Searches run** (VERIFIED)
- PRs: `34675` (1 result, #34679), `CronFreshnessPolicy` (4, all closed), `get_smallest_cron_interval` (4, all closed), open `freshness policy` (11), open `croniter` (3), open `cron` (18).
- PR lists by author: anuthebananu, officialpm, mart-j-b-keizer.
- Issues: `croniter OR "cron freshness" OR refresh_workspace`.
- None shows an open PR on deserialization-time validation.

**Commit history** (VERIFIED)
- `freshness.py`: last change 2026-05-12, a type-checker syntax commit.
- `schedules.py`: last change 2026-05-14, also typing. No indirect fix.
- a49e397 (#32954, 2025-12-04) moved single-time weekday crons off croniter, which is why `0 9 * * 1-5` is cheap today.

**Availability: available.** The earlier author agreed to do this ("I can move the `get_smallest_cron_interval` call to only run on fresh instantiation") but never pushed it. The PR sat for a year and closed 16 days ago; they have no open PRs. Credit them.

## 2. Policy

**AI policy: none found.** I searched `.github/`, `docs/docs/about/`, `README.md` and `CLAUDE.md` at the pinned commit (VERIFIED). `CLAUDE.md` and `.claude/` instruct coding agents working in the repo and do not regulate contributors. In practice:
- #34269 says it was generated with Claude Code, and a maintainer approved and merged it.
- #34316 and #33642 disclose AI assistance, and both were merged.

**Claiming and discussion** (VERIFIED, https://github.com/dagster-io/dagster/blob/master/docs/docs/about/contributing.md)
- "We're particularly looking for bugfix and [integration library] contributions. There are more constraints on core feature additions, so we encourage you to open an issue to discuss any core feature idea with maintainers before investing time."
- There is no assignment or claim procedure. A bugfix does not need prior approval.

**CLA / DCO:** no text found in the repository and none mentioned on the PR pages sampled. A check could still appear on a first PR (UNVERIFIED).

**First public step, taken by the human:** comment on #34675. Suggested content:
- #34679 fixes the memory half. The per-load validation cost remains.
- Your own numbers.
- gibsondan suggested separating code-defined from loaded policies on #32626. You intend to send that small PR unless someone objects.

If #34679 merges first and closes the issue, open a short new issue about the CPU cost instead.

**AI assistant limits:** no written rule restricts it. Our rule applies: the human posts, writes and defends everything, and discloses assistance in the PR body.

## 3. Reproduction

Environment: pinned commit above, installed editable from a private copy, Python 3.13.18. Load average was 11 to 15 on 4 vCPUs, so I used process CPU time. **Treat all times as indicative; the counts are deterministic.**

### 3a. One policy, one deserialization (MEASURED, `bench_deserialize.py`, median of 15)

| Policy | master | option A | Work on master |
|---|---|---|---|
| `0 6 * * *` | 2.32 ms | 0.021 ms | 1001 fast-path steps |
| `0 9 * * 1-5` | 2.81 ms | 0.020 ms | 1001 fast-path steps |
| `0 9 * * 1` | 6.07 ms | 0.018 ms | 1001 fast-path steps |
| `*/15 * * * *` | 4.77 ms | 0.019 ms | 1001 fast-path steps |
| `0 9 1,15 * *` | 25.1 ms | 0.018 ms | 966 croniter conversions |
| `*/15 7-18 * * 1-5` | 31.6 ms | 0.018 ms | 2010 croniter conversions |
| `0 6,12 * * *` | 36.0 ms | 0.018 ms | 2004 croniter conversions |
| `0 9 15 * 1` | 82.6 ms | 0.018 ms | 3006 croniter conversions |
| time window, 24 h (control) | 0.014 ms | 0.014 ms | 0 |

Under option A both counters are zero for every cron. This confirms the first-wave numbers.

### 3b. Workspace refresh end to end (MEASURED, `bench_refresh.py`)

A real gRPC code-server subprocess with 200 assets, then `WorkspaceProcessContext.refresh_workspace()`, the method the daemon controller calls. CPU of the calling process, median of 3.

| Policy on all 200 assets | master | option A | Interval checks per refresh, master / A |
|---|---|---|---|
| none | 0.023 s | 0.031 s | 0 / 0 |
| time window | 0.025 s | 0.025 s | 0 / 0 |
| cron `0 6 * * *` | 0.443 s | 0.028 s | 200 / 0 |
| cron `0 6,12 * * *` | 8.033 s | 0.029 s | 200 / 0 |

- Exactly one check runs per policy per refresh, so cost is linear in the number of cron policies.
- The code server had not changed between refreshes. The same definitions are fetched and validated again each time.

### 3c. Definition loading (MEASURED, `bench_construct.py`)

Option A does not help here. Constructing 100 policies took 230 ms for `0 6 * * *` and 4001 ms for `0 6,12 * * *`. With an in-process memo on the helper: 2.6 ms and 40.6 ms. Any process that imports the definitions and builds a policy per asset pays this.

### 3d. The reported leak (MEASURED, `leak_entries.py`)

50 deserializations of `0 6,12 * * *` add 54 cache entries on master, matching the reporter's 1.04 to 1.1 each. Under option A they add 0. So option A removes this source of the leak even without #34679, but it does not fix the cache itself.

### 3e. The check can reject a policy it already accepted (MEASURED, `show_nondeterminism.py`)

The sampling window starts at "now minus 365 days", so the answer can change with the date. For `0,15,30,45,59 0,2,4,...,20,23 15 * 1`, the sampler returns 14 minutes with the clock at 2026-01-01 and 1 minute at 2026-02-01. A policy with a 10-minute bound is accepted in January and raises `CheckError` on load in February. **The cron is contrived**: all 330 ordinary patterns in 5b agreed with the exact answer. Use it as an argument, not as a claim that users hit it.

### 3f. Tests (MEASURED)

`dagster_tests/freshness_tests`, `scheduler_tests/test_cron_string_iterator.py` and `daemon_tests/test_freshness_daemon.py`, plus three candidate tests:
- option A: 276 passed.
- master: 275 passed, 1 failed. The failure is the new no-sampling test, as intended.

I did not run the full suite, ruff, `ty`, or the graphql tests.

## 4. Root cause (confidence: high)

Paths are under `python_modules/dagster/dagster/` at the pinned commit.

1. `_daemon/controller.py:281` calls `refresh_workspace()` once more than `RELOAD_WORKSPACE_INTERVAL = 60` seconds (line 51) have passed.
2. `_core/workspace/context.py:1281` reloads every location, building a new `GrpcServerCodeLocation` for each.
3. `_core/remote_representation/code_location.py:747-751` fetches the full repository snapshot, with no shortcut when `server_id` is unchanged.
4. `_api/snapshot_repository.py` deserializes `RepositorySnap`, including the `freshness_policy` on each `AssetNodeSnap` (`external_data.py:989`).
5. `_core/definitions/freshness.py:209`, in `CronFreshnessPolicy.__new__`, always calls `get_smallest_cron_interval`, although the same method already branches on whether the bound arrives as a `SerializableTimeDelta`.
6. `_utils/schedules.py:919` samples up to 1000 ticks from now minus 365 days. Crons outside the hourly, daily, weekly and monthly fast paths go through croniter.

**What would falsify it:** a refresh in which the interval check runs fewer times than there are cron policies, or a profile of an affected daemon dominated by something else. I have no profile from a real deployment.

### Realistic impact

- **Who pays (VERIFIED from code):** the daemon on every refresh; any webserver when it loads or reloads a location. Reading a policy already in memory does not re-validate, so this is not a per-GraphQL-request cost.
- **Who does not pay:** deployments with no cron freshness policies.
- **How much (INFERRED, linear extrapolation of 3a, one minute of daemon time):**

| Cron policies | Daily cron, 2.3 ms | Multi-time cron, 36 ms |
|---|---|---|
| 100 | 0.2 s | 3.6 s |
| 500 | 1.2 s | 18 s |
| 1700 | 3.9 s | 61 s |

- The work is pure Python on the controller thread, so it should also compete for the interpreter lock with the sensor, asset and freshness daemon threads (INFERRED, not measured).
- **On the reporter's numbers:** 30 entries per second is about 1,700 slow-path policies if the refresh period were 60 s. At 36 ms each, that would take over a minute per refresh, so their mix or hardware must differ, or schedules and sensors add entries too. Do not claim "a full core" for them. Ask for a py-spy profile.

## 5. Design options

**A. Minimal: skip the interval check when loading a stored policy. Recommended.**
- Wrap the check in `if not isinstance(lower_bound_delta, SerializableTimeDelta)`. Prototype: `option_a.patch`.
- Benefit: as in 3a and 3b.
- Risk: a stored policy that violates the bound now loads. Someone who passes a `SerializableTimeDelta` directly also skips the check.
- Regressions: none found; the load path only loses work.
- The type test is implicit, though the method already relies on it. A reviewer may prefer an explicit signal.

**B. Broader: make the interval cheap and deterministic.**
- B1: memoize `get_smallest_cron_interval` by cron string and timezone. One line, and it fixes definition loading (3c). It freezes a time-dependent answer for the process lifetime.
- B2: compute the UTC answer exactly from the times of day and the smallest gap between active days. The prototype `exact_interval_prototype.py` matched the sampler on all 330 cron strings tried, averaging 9.4 ms against 41.9 ms uncached. It covers UTC only, which is all this caller uses.
- B2 also answers gibsondan's determinism concern. It is a real design change with DST and special-syntax questions, and it resembles the PR that stalled.

**C. Architectural: do not re-fetch or re-deserialize a location whose `server_id` is unchanged.**
- Removes all repeated snapshot work, not only cron policies.
- Risks: image metadata can change without the server ID changing (the comment at `context.py:1185` says so), dynamic definitions, and staleness. It needs maintainer agreement and a design discussion first.
- Without cron policies a 200-asset refresh cost only about 25 ms here, so the case for C needs large-workspace measurements.

**Recommendation:** A alone in the first PR. Mention 3c and offer B1 or B2 as a follow-up if maintainers want it.

## 6. Benchmark strategy

- I found no benchmark harness for this area in the `dagster` package (VERIFIED by a search for "benchmark" in `python_modules/dagster`). Precedents: #33660 put a before/after table in the PR body, and #32954 used a one-off script.
- A maintainer would reasonably expect the 3a table for one fast-path and one slow-path cron, the 3b refresh numbers, and a control showing time-window policies unchanged.
- Put a behavioural test in the repo, not a timing test: patch the helper to raise and assert that deserialization succeeds.
- Re-run on a quiet machine before publishing any time.

## 7. Correctness: invariants and tests

**Must hold**
- `FreshnessPolicy.cron(...)` still rejects a bound larger than the smallest interval, an invalid cron, a bound under one minute, and an invalid timezone, with the same messages.
- The serialized form does not change, so mixed versions of daemon and code server keep working.
- Round-trip equality is preserved.
- The cheap checks still run on load. The prototype keeps them.

**Why skipping is safe:** the check has been in place since the class was introduced (#30331, June 2025), so stored policies normally passed it when built (INFERRED). The evaluator (`freshness_evaluator.py:86-153`) only subtracts the bound from the last completed tick, so an over-wide bound would give a lenient result, not a crash.

**Existing tests:** `freshness_tests/test_internal_freshness.py:245-380` (validation and serdes), `scheduler_tests/test_cron_string_iterator.py:1158-1300` (interval helper).
**Needed:** the three in `test_option_a.py` (no sampling on load, construction still validates, cheap checks still run on load).

**Separate issue, do not mix in:** the policy's timezone is not passed to the interval check, so DST-shortened days are ignored. Fixing that could reject policies that are valid today.

## 8. People and process

- **Reviewers:** `CODEOWNERS` covers only `js_modules`. gibsondan reviewed the earlier attempt and the cron code. In 2026, jamiedemaria, smackesey and cmpadden approved the external core PRs sampled. OwenKephart worked on freshness in 2025.
- **PR template:** Summary & Motivation, Test Plan, Changelog (optional, or delete it).
- **CI:** external Buildkite runs wait at an unblock step that needs a maintainer (comment on #34316).
- **Documented review time:** "around one business day".

**Actual time to first maintainer review, 8 external PRs** (VERIFIED dates; a convenience sample, not random)

| PR | Opened | First maintainer review | Days | Outcome |
|---|---|---|---|---|
| #34509 | 2026-12-02 | 2026-12-02 | 0 | Merged same day (repeat contributor) |
| #34582 | 2026-12-10 | 2026-12-11 | 1 | Merged (same contributor) |
| #33474 | 2026-02-21 | 2026-03-23 | 30 | Merged |
| #34316 | 2026-10-16 | 2026-12-16 | 61 | Merged |
| #34269 | 2026-10-07 | 2026-12-18 | 72 | Merged |
| #33642 | 2026-03-19 | 2026-06-12 | 85 | Merged 2026-06-30, after a ping |
| #34267 | 2026-10-07 | none | 78+ | Open |
| #33952 | 2026-06-23 | none | 184+ | Open |

The two fast ones share an established author. **Plan for one to three months**, and one polite ping.

## 9. Effort, hardware, GSoC

- **Option A:** 1 to 2 human days including setup, understanding serdes, tests, `just ruff`, and a clean benchmark. **B2:** another 3 to 5 days. **C:** weeks, mostly agreement.
- **Hardware:** a laptop. No GPU or cluster.
- **GSoC:** the first-wave report lists Dagster among organizations with no organization entry or accepted project in 2024-2026 (`G-org-history.md:104`). A web search today found no GSoC mention for Dagster. I could not confirm this on the GSoC site, whose archive page returned no organization list.

## 10. Why it might be rejected

- **It sits unreviewed.** This is the most likely bad outcome.
- **#34679 merges, closes the issue, and the CPU cost looks solved.** A visible comment now reduces this.
- **A maintainer or officialpm does it first.** It is a few lines, and officialpm has seven PRs in the repository and is already on this issue.
- **gibsondan prefers removing sampling altogether.** His first preference on #32626 was "aiming to get the sampling path out entirely"; separating the code paths "could also work".
- **#33952 lands** and weakens the urgency, since each tick becomes cheaper.
- **Impact looks niche.** For daily crons, 500 policies cost about one second per minute.

## Scores (proposed)

| Dimension | Score | Reason |
|---|---|---|
| Production impact | 8 / 18 | Real and recurring in the daemon, but only with cron freshness policies, and heavy only for multi-time crons |
| Performance benefit | 11 / 15 | Measured 100x or more per policy; refresh 8.03 s to 0.03 s in a synthetic 200-asset workspace; no production profile |
| Depth | 4 / 12 | Option A is a small conditional; B2 would raise this |
| Demand | 9 / 12 | Maintainer suggested this split on #32626; nothing yet on the new issue |
| Reproducibility | 10 / 10 | Deterministic counts |
| Feasibility | 10 / 10 | Prototype passes targeted tests |
| Ownership | 4 / 8 | Cron and freshness code has more to do, but it is a small area |
| GSoC | 0 / 7 | No route found |
| Portfolio | 3 / 5 | Clear before/after story, small change |
| Reviewability | 3 / 3 | One condition plus tests |
| **Subtotal** | **62** | |

Penalties: **-2** active competing work (#34679 closes the same issue, #33952 overlaps); **-1** unclear current maintainer interest (issue untriaged, earlier PR went stale). **Net 59.** No policy conflict.

## Field summary

| Field | Value | Label |
|---|---|---|
| Repository | dagster-io/dagster | VERIFIED |
| Issue | https://github.com/dagster-io/dagster/issues/34675 | VERIFIED |
| Status | Open, unassigned, no comments, Backlog | VERIFIED |
| Last checked | 2026-12-24 23:11 UTC | VERIFIED |
| Problem | Interval validation re-runs on every policy deserialization | MEASURED |
| User impact | Daemon CPU each refresh, linear in cron policies; code-location load time | MEASURED (synthetic), INFERRED (production) |
| Source files | `freshness.py:181-237`, `schedules.py:919`, `code_location.py:747`, `context.py:1281`, `controller.py:281` | VERIFIED |
| Existing implementation | Samples up to 1000 ticks from now minus 365 days, on construction and on load | VERIFIED |
| Suspected root cause | Validation in `__new__` does not separate construction from load | MEASURED |
| Evidence | Sections 3a to 3f | MEASURED |
| Proposed investigation | Quiet-machine benchmark; py-spy profile from the reporter | - |
| Possible implementation | Option A, then B1 or B2 if wanted | MEASURED (prototypes) |
| Benchmark strategy | Table in the PR body plus a behavioural test | INFERRED |
| Correctness risks | Invalid stored policies would load; implicit type marker | INFERRED |
| Effort / hardware | 1 to 2 days / laptop | INFERRED |
| Maintainer activity | gibsondan on cron; 0 to 85 days to first review in 6 PRs, 2 more unreviewed | VERIFIED |
| Related PRs / competing work | #34679, #33952, #32626; none open on this exact change | VERIFIED |
| Contribution instructions | `docs/docs/about/contributing.md`; bugfixes welcome | VERIFIED |
| AI policy | None found; disclosed AI-assisted PRs merged | VERIFIED |
| GSoC | No route found | VERIFIED (first wave), not confirmed on the GSoC site |
| Score / confidence | 59 net / high on the bug, medium on timing and impact | - |
| Rejection reasons | Section 10 | INFERRED |

## Not done

- No run against a real or Postgres-backed deployment, and no daemon profile.
- No measurement of webserver effects or interpreter-lock contention.
- No full test suite, ruff or `ty`.
- Three of the first-wave claims were re-checked (code path, timings, maintainer comments) and held.
