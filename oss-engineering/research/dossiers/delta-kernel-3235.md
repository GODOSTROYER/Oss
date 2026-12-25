# delta-kernel-3235: duplicate `FileActionKey` allocations in incremental scans

Labels: VERIFIED (fetched or read this session), MEASURED (run this session), INFERRED, HYPOTHESIS, UNVERIFIED.
All paths and lines are at `bfa35448832c3a2abc28e0b7d4ade4a26caee4e7` (main, 2026-12-24, v0.32.0).

## 1. Verdict

- **The defect is real, and a small fix works.** Every surviving file key is stored twice while the stream is open. A prototype of about 45 changed lines halves that state (15.3 MB saved per 100k file actions) and removes one or two allocations per row. The `incremental_scan` integration tests pass with it.
- **The absolute saving is small in ordinary use.** 10k file actions save 1.7 MB. The range cannot reach back past the checkpoint the snapshot loaded from, so most ranges are short. With several commits, the default engine's read-ahead buffers dominate and vary by more than the saving.
- **It only affects an opt-in API.** I found no use of it in duckdb-delta or delta-rs.
- **It is free to approach, but ask first.** No assignee, comment or linked PR. The issue lists three designs without choosing one, and open PR #4577 edits the same lines.
- **Main process risk: review.** One outside contributor has three PRs here with no human review after 52 to 67 days.
- **Use:** a good first contribution or credibility step. Too small to be the flagship.

## 2. Status today

Checked 2026-12-24 23:35 UTC, #3235 re-read 2026-12-25 00:29 UTC.

| Item | #3235 | #3233 |
|---|---|---|
| State, label | Open, enhancement | Open, enhancement |
| Author, date | DrakeLin, Sep 2 2026 | DrakeLin, Sep 2 2026 |
| Assignee, comments | none, none | none, none |
| Linked PRs | none | none |

All VERIFIED at https://github.com/delta-io/delta-kernel-rs/issues/3235 and https://github.com/delta-io/delta-kernel-rs/issues/3233.

- **Willingness to contribute:** neither issue contains a statement by the reporter. DrakeLin wrote the incremental scan (#2519, #2520, #2860, #2864). The newest update in DrakeLin's PR list is Oct 22 2026 (VERIFIED). Whether DrakeLin still works on the project is UNVERIFIED.
- **Triage issue #3796** (scovich, Nov 3) does not mention either issue. Its warning, "DO NOT use LLM agents to take automated action based on this list", covers its own list.

**What #3235 asks for** (VERIFIED, short quotes):

- "a shared immutable key representation", "a single map from key to seen/live-add/remove classification", or (paraphrased) a dedup API that returns ownership.
- "The public terminal summaries should retain their current semantics."
- "Benchmark both memory and CPU."
- "avoid imposing atomic reference-counting or an extra allocation on the normal non-incremental scan path" unless measured.

**PR searches** (VERIFIED through GitHub search pages):

| Search | Relevant results |
|---|---|
| `3235` | only #3678, which does not mention the issue |
| `3233` | #4031, #3711, #3690, #3596, none about it by title |
| `FileActionKey` | #4235, #3295 open; #2698, #2298, #2192 closed |
| `seen_file_keys OR live_adds` | #4718, #4577, #4102, #4235 open |
| `incremental scan` | first 25 of 283 read; #4577 relevant |
| `dedup OR duplicate allocation memory` | first 25 of 89 read; #4577, #3775, #4102 |
| author DrakeLin | first 25 of 252 read; none |
| author ivanv-db, qw33ha, jtuglu1 (perf) | none covers this |

**Commit history:** 18 commits shown for `incremental_scan/mod.rs` and 16 for `log_replay/mod.rs`. None fixes this, and the clone is still at line 748 (VERIFIED).

## 3. Competing and adjacent work

- **#4577** (ivanv-db, opened Dec 17, open). Adds `remove_stats` and replaces the internal `removes` set with a map, `TrackedRemoves`. No human review; jtuglu1 asked to review on Dec 22. I read its code: `seen_file_keys` and the clone remain, and `into_keys_and_stats` clones every removed key again. So a removed key would exist three times while the summary is built (INFERRED from the code). The author accepted the `removes`/`remove_stats` duplicate to avoid breaking the public set.
- **#4102** (xyzhao-s, opened Nov 24, open, reviewed by sanujbasu and scottsand-db, no approval). Lets incremental scans cross checkpoints. It would allow much longer ranges, which makes #3235 matter more. It does not remove the clone.
- **#4718** (chiinlquah, opened Dec 24, open). Fixes correctness bug #2945 by recording every pruned commit Add in the ordinary scan's seen set. Its description reports 12.29 MiB peak heap at 99% pruning with 100k commit Adds. This makes #3233 more useful. It does not touch incremental scans.
- **#4235** is a deliberately broken test fixture for the AI reviewer and "is not intended to merge". The first-wave note that it "adds tests" is wrong.
- **#3234** (compact encoding of scan state) looks obsolete, because v0.32.0 removed `SerializableScanState` in #4469 (INFERRED).

## 4. Precedents: what maintainers think of this kind of work

- **#2192** (chiinlquah, closed Apr 1). Borrowed lookups to avoid allocating keys for files already seen. scovich, Mar 27: it "seems to introduce exactly the sort of complexity in the name of performance that kernel tries to avoid", citing "don't optimize, just don't pessimize", and asked whether existing behaviour "qualifies as a pessimization that needs to be fixed". The author shelved it. It had reported 12.5% lower peak heap.
- **#2698** (DrakeLin, closed Jun 18). A faster hasher for the seen set: "Doesn't really help".
- **#2186** (chiinlquah, merged in one day). Pre-sizes the scan seen set. scovich: "LGTM". Small and simple.
- **#1676** (fvaleye, merged Feb 20). Pre-allocation. emkornfield first asked for removal of changes that "likely aren't necessary unless we have strong proof they are bottlenecks".
- 35 PRs with "perf" in the title have merged. Performance work is welcome when it is simple.

INFERRED: #3235 fits "don't pessimize" better than #2192 did. Cloning a key that is about to be moved is waste, and the fix does not add a type or dependency. Say this in one sentence and let the diff size prove it.

## 5. Policy and first public step

`AI_POLICY.md` (VERIFIED, https://github.com/delta-io/delta-kernel-rs/blob/main/AI_POLICY.md):

- "you must fully understand every line of the resulting contribution. You should be able to explain the design, justify implementation choices, and debug issues during review."
- "You may use AI tools to draft [the PR description] ... You are responsible for checking its accuracy".
- "do not paste raw AI output as-is" (comments and reviews).
- "PRs that appear to be raw AI output submitted without meaningful engagement from the author may be closed without review."
- "Automated bots or agents that post AI-generated content without human review are strictly prohibited".

No general duty to disclose AI use was found in this file, `CONTRIBUTING.md` or the PR template. An "ai-assisted" label exists on at least #4640. Voluntary disclosure is sensible. **Class: restricts_autonomous.**

`CONTRIBUTING.md` (VERIFIED): trivial fixes may go straight to a PR. Larger work starts with an issue and "some consensus". "We require two approvals from code owners for any PR to be merged." "PRs from contributors who do not review others' work will be lower priority". Titles use conventional commits. No claiming rule, DCO or CLA text was found there; whether a check runs on PRs is UNVERIFIED.

**First public step (human, in their own words):** comment on #3235 with the measured numbers and one proposed design (option A). Tag DrakeLin, and ask whether to land before or after #4577. A useful step before that is a real review of #4577, pointing out the third copy.

- **AI may:** help with code, tests and drafts that the human checks line by line.
- **AI may not:** post anything, or act as the author in review.

## 6. Root cause

Confidence: **high**.

1. `kernel/src/incremental_scan/mod.rs:748`: `check_and_record_seen(key.clone())` allocates a second path, and a second DV id when present.
2. `kernel/src/log_replay/mod.rs:137-152`: the clone is moved into `seen_file_keys` if new, or dropped if already seen. So duplicate rows pay for an allocation that is immediately freed.
3. `kernel/src/incremental_scan/mod.rs:758` and `:761`: the original goes into `live_adds` or `removes`.
4. `seen_file_keys` (line 291) stays alive until `into_summary` returns, although after the last batch nothing reads it.

`seen` is exactly `live_adds` + `removes` + Adds pruned by the predicate, and those three are disjoint. Only the pruned Adds need a separate record.

The clone is a consequence of reusing `FileActionDeduplicator`, whose API takes ownership.

**What would falsify it:** held bytes that do not halve when the clone is removed. They do (section 7).

**Limits on real impact:**

- `build()` returns `None` when the snapshot no longer holds the commits back to the base (lines 164-166). That happens when it loaded from a checkpoint above the base (VERIFIED in the user guide). Ranges are therefore bounded by the checkpoint interval until #4102 lands.
- `into_summary` already returns one copy. The duplicate exists only while the stream is open.
- Consumers: `duckdb/duckdb-delta` and `delta-io/delta-rs` default branches contain no `incremental_scan` text in `src` and `*.rs` respectively (VERIFIED by clone and grep). The API is exposed in FFI, so closed or other engines may use it (UNVERIFIED).

## 7. Reproduction and measurements

Scripts and raw output: `/home/user/Oss/oss-engineering/investigations/delta-kernel-3235/` (README has the commands).

**Setup:** rustc 1.97, release build, arrow 60, `DefaultEngine` on local files, counting global allocator. Synthetic log with 89-character partitioned Spark-style paths and about 500 bytes of stats per Add. Three runs each. The tables are synthetic, not from production.

**Variants (prototypes only):**

- **base**: main
- **A1**: no clone; check the three disjoint sets
- **A2**: one map with a state per key, split into the public sets at the end
- **box**: `Box<str>` fields (#3233)

**Dedup state held at the end of the stream, before `into_summary`** (MEASURED, repeatable to about 0.03 MB):

| Range | base | A1 | A2 | box | A1 + box |
|---|---|---|---|---|---|
| 10k Adds, 10 commits | 3.41 MB | 1.72 | 1.85 | 2.89 | 1.46 |
| 100k Adds, 100 commits | 30.6 MB | 15.3 | 16.4 | 26.4 | 13.2 |
| 50k Adds + 50k Removes | 30.6 MB | 15.3 | 16.4 | 26.4 | 13.2 |
| 100k rows, 25k distinct paths | 7.6 MB | 3.8 | 4.1 | 6.6 | 3.3 |
| 50k DV replacements (100k actions) | 37.4 MB | 19.5 | 20.6 | 31.6 | 15.8 |
| 1M Adds, 100 commits | 383.5 MB | 191.7 | 208.5 | 316.4 | 158.2 |

**Allocation counts for the whole scan** (MEASURED, repeatable to a few hundred):

| Range | base | A1 | Change |
|---|---|---|---|
| 100k Adds | 262k | 162k | -38% |
| 50k DV replacements | 664k | 464k | -30% |
| 1M Adds | 2.45M | 1.45M | -41% |

**Peak heap** (MEASURED):

| Case | base | A1 | Note |
|---|---|---|---|
| 1 commit, 50k Adds, summary | 18.5 MB | 10.9 MB | repeatable, -41% |
| 1 commit, 50k Adds, `into_listing` | 56.7 MB | 49.0 MB | repeatable, -14% |
| 1M Adds, summary | 423-426 MB | 239-251 MB | about -42% |
| 100k Adds, 100 commits, summary | 34-110 MB | 123-152 MB | **noise**: read-ahead buffers dominate |

The last row is important. In the most realistic shape, process peak with the default engine shows no visible benefit, because buffered commit batches vary by tens of MB between runs. With `into_listing`, the final retained size is also the same in base and A1 (93.1 MB for 100k Adds).

**CPU:** instruction counts from a std-only model of the dedup step, 100k keys, key construction subtracted (MEASURED, callgrind):

| Shape | base | A1 | A2 |
|---|---|---|---|
| Adds only | 326M | 181M (-44%) | 185M (-43%) |
| Half Removes | 325M | 235M (-28%) | 185M (-43%) |

This saves roughly 900 to 1,450 instructions per row. A1 does not add hashing in the common case, because `HashSet::contains` on an empty set returns without hashing. With predicate pruning, a new key can need three lookups and one insert (four hashes) against three in base. I did not measure that case.

End-to-end wall time was indicative only (load average 10 to 18) and I claim no speedup. The 1M case ran 4.0 to 5.3 s in base and 3.4 to 3.7 s in A1.

**#3233 findings** (MEASURED):

- The key shrinks from 48 to 32 bytes. At 1M keys that is 33.5 MB per set.
- With deletion vectors it **adds one allocation per DV key** (664k to 764k for 100k actions), because the id is built with `format!` and has spare capacity. Total memory still falls 16%.
- Benefit to ordinary scans: about 1.0 MB in the 50k single-commit case (10.1 to 9.1 MB held between batches). Only commit files feed the seen set, not checkpoints, so most scans hold few keys.

**Tests with A1 applied** (MEASURED):

- `cargo test -p delta_kernel --test incremental_scan`: 64 passed.
- `--lib --features adaptive-metadata-in-dev -- incremental_scan log_replay`: 107 passed, 1 failed on the first run. The failure, `print_table_configuration`, asserts on captured log text in change-data-feed code. It passed alone three times and in a full rerun (108 passed), and base also gives 108 passed. I read it as an unrelated flaky test (INFERRED).
- Mutation check: when A1 does not record pruned Adds, `pruned_newest_add_suppresses_older_matching_duplicate` fails. The riskiest invariant is already covered.
- Not run: FFI tests, the full workspace, clippy, and the project's criterion suite.

## 8. Design options

| | A. Drop the clone, check the disjoint sets | B. One classification map | C. Shared key or new dedup API |
|---|---|---|---|
| Change | about 45 lines in two files | about 75 lines | touches the common log replay code |
| Held memory | -50% | -46% | -40% or so for `Arc<str>` (HYPOTHESIS) |
| Terminal step | unchanged | rebuilds both sets: about 0.4 to 0.5 s at 1M keys here (indicative), with a second memory bump (276 to 311 MB) | unchanged, or a public type change |
| Public API and FFI | unchanged | unchanged | may change |
| Fit with #4577 | easy: `contains_key` on its map | overlaps its `TrackedRemoves` | poor |
| Main regression risk | extra lookup for pruned Adds | slower `into_summary` | refcount cost in ordinary scans, which the issue rejects |

**Recommend A.** It is the smallest, has the best memory result and needs no work at the end.

A clean version should not pass a "pruned" set off as the deduplicator's seen set, as the prototype does. Options are a borrowed `is_seen` plus an explicit `record`, or extracting the key without a seen set. Ask the maintainer which they prefer.

**#3233 is a separate follow-up PR.** It is about 10 lines and touches every log replay path. Do not bundle them: scovich objected to bundling in #2192.

## 9. Benchmark strategy

- **No incremental-scan benchmark exists** in `benchmarks/` or `mem-test/` (VERIFIED by grep).
- **Best fit is the new heap-budget style of #4716** (`mem-test/tests/native_memory.rs`, merged Dec 24): `SyncEngine::in_memory()` avoids read-ahead noise, so counts repeat. Ask before adding to that file, since its limits need human sign-off. Its comment tells agents never to raise limits automatically.
- **Alternative:** a manual dhat test next to `mem-test/tests/dhat_large_table_log.rs`.
- **CPU:** report instruction or allocation counts, and use `/bench` on the PR to show ordinary scans do not regress. CI fails a benchmark that is 15% slower. `BENCH_TAGS=base` does not exercise incremental scans.
- **A maintainer should see:** held bytes and allocation count before and after for a small, a medium and a large range; a predicate-pruned case; and an honest line about read-ahead dominating the peak.

## 10. Correctness invariants

1. Newest wins, keyed by `(path, dv_unique_id)`. Never by path alone (#701: within one commit, a DV update removes and adds the same path).
2. A Remove hides every older Add with the same key.
3. A pruned Add hides older duplicates but never enters `live_adds` or the selection vector.
4. Removes are never pruned.
5. The three sets stay disjoint, and together equal everything seen.
6. Public `HashSet<FileActionKey>` fields and FFI iteration are unchanged.
7. After an error, the stream refuses to give a summary.

**Existing tests:** cancellation chains, DV updates, split batches, pruning with duplicates, base classification, equivalence with a full scan, and adaptive-metadata paths.

**Add:** a key that is added, removed and re-added several times in one range, with pruning; and a memory test. #4577's review also notes that the repeated add/remove case is untested.

## 11. People and review speed

- **CODEOWNERS:** no file at the root or in `.github/` in this clone (VERIFIED). Approval rules are configured elsewhere (INFERRED).
- **Likely reviewers:** thinh2 and sanujbasu approved #2519; sanujbasu and scottsand-db review #4102; jtuglu1 asked to review #4577; chiinlquah and scovich know this trade-off.

Sample of nine PRs (VERIFIED). Affiliation is not shown on the pages, so "outside" is INFERRED:

| PR | Author | First human reply | Outcome |
|---|---|---|---|
| #3366 | fallintoplace | 2 days | merged in 3 days |
| #3493 | fallintoplace | 5 days | merged in 9 days |
| #4099 | praveer35 | 1 day | merged in 17 days |
| #4489 | PorridgeSwim | 2 days | merged in 7 days |
| #3774 | qw33ha | none in 52 days | open; perf work for sibling issue #3232 |
| #3775 | qw33ha | none in 52 days | open |
| #3660 | qw33ha | none in 67 days | open |
| #3613 | mangeshraut712 | none in 60 days | closed; author's fork deleted |
| #4577 | ivanv-db | none in 7 days | open |

- Median of the four that were answered: 2 days. Four of nine never got a reply in 52 days or more.
- **#3774 is the closest comparison:** same reporter, same date, same type of issue, with a dhat test showing 105.7 to 5.0 MB. It has had no review. The two authors who asked publicly were waiting for a maintainer to approve CI on their PRs.
- The likely difference is that merged ones were small fixes or had an engaged reviewer (HYPOTHESIS).
- 373 PRs are open.
- **PR template:** `## What changes` and `## How do you know it works?` are required; public API changes need their own section; keep it short.

## 12. Effort, hardware, GSoC

- **Effort:** 2 to 3 human days for A, a memory test and the write-up; 1 more for #3233. Add rebase time for #4577 and #4102. Reading the log replay protocol rules is most of the learning.
- **Hardware:** any laptop. A release build of the harness took 33 minutes on this loaded machine.
- **GSoC:** The Linux Foundation is in Google's 2025 and 2026 organization lists; Delta Lake and LF AI & Data are not matched in either (VERIFIED at `summerofcode.withgoogle.com/api/program/2026/organizations/`). One search found no Delta idea under any organization. The Linux Foundation ideas page returned 403, so I could not read it in full. No 2027 route found.

## 13. Reasons it might be rejected

1. "Is this really a problem?" At 10k actions it saves 1.7 MB for a short time.
2. With the default engine, peak memory does not visibly improve on multi-commit ranges.
3. No known user has complained. The issue comes from a code audit, and no maintainer has replied to it.
4. #4577 lands first and forces a redesign, or its author fixes it in passing.
5. Reviewers may prefer the classification map, or consider three lookups less clear than one set.
6. It may simply not be reviewed, as with #3774.
7. A small change like this can look like PR farming unless the contributor also reviews others' work.

## 14. Field summary

| Field | Value |
|---|---|
| Repository | delta-io/delta-kernel-rs |
| Issue | https://github.com/delta-io/delta-kernel-rs/issues/3235 |
| Status | open, unassigned, no comments, no PR (VERIFIED) |
| Last checked | 2026-12-25 00:29 UTC |
| Problem | each key stored twice during an incremental scan (VERIFIED) |
| User impact | connectors that keep a cached file listing; 15.3 MB per 100k actions (MEASURED) |
| Source files | `kernel/src/incremental_scan/mod.rs`, `kernel/src/log_replay/mod.rs` |
| Existing implementation | three `HashSet<FileActionKey>` plus a clone per row (VERIFIED) |
| Root cause | ownership-taking dedup API; high confidence (MEASURED) |
| Proposed investigation | measure the pruned case; agree the design and order with #4577 |
| Possible implementation | option A |
| Benchmark strategy | heap-budget test with the synchronous engine, plus `/bench` |
| Correctness risks | losing pruned Adds; keying by path only |
| Effort | 2 to 3 days |
| Hardware | any laptop |
| Maintainer activity | very active repository, uneven for outsiders (VERIFIED, 9 PRs) |
| Related PRs | #4577, #4102, #4718, #2192, #2698, #2186, #3774 |
| Competing work | none direct; #4577 overlaps |
| AI policy | restricts_autonomous |
| GSoC | none found |
| Confidence | high on mechanism and numbers; medium on acceptance |

## 15. Proposed score

| Criterion | Score | Reason |
|---|---|---|
| Production impact (18) | 5 | opt-in API, short ranges, no public consumer found |
| Measured benefit (15) | 9 | state halved, about 40% fewer allocations; multi-commit peak unchanged in practice |
| Technical depth (12) | 5 | ownership and dedup semantics, small surface |
| Maintainer demand (12) | 6 | filed by a Collaborator with acceptance criteria; no follow-up |
| Reproducibility (10) | 9 | deterministic harness |
| Feasibility (10) | 9 | prototype passes the tests I ran |
| Ownership (8) | 5 | leads to #3233, #3545 and memory tests |
| GSoC (7) | 1 | no route found |
| Portfolio (5) | 3 | clear, honest small result |
| Reviewability (3) | 3 | about 45 lines |
| **Subtotal** | **55** | |

| Penalty | Points |
|---|---|
| Unclear maintainer interest: no reply on the issue, "don't optimize" precedent, sibling PR unreviewed for 52 days | -4 |
| Overlap with open #4577 and #4102 | -2 |
| **Total** | **49** |

No policy exclusion, provided the human owns the work and posts personally.
