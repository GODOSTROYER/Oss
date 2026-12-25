# Ranked opportunity report

Last updated: 2026-12-25 03:30 UTC. Every issue status below was read on the date shown in its own entry; statuses change, so re-check before acting.

**Recommendation.** Primary ecosystem: Apache Arrow Rust (arrow-rs), with Apache DataFusion as part of the same ecosystem only for work the owner personally directs. Complementary ecosystem: Apache Calcite. Long-term target: committer in Arrow Rust or DataFusion. First contribution: the arrow-rs fix below, which is implemented, tested and benchmarked locally and waits for the owner's review.

**Why this one first.** It is the only candidate that is unowned, permitted by the project's AI policy with disclosure, fully reproduced with deterministic evidence, small enough to review in one sitting, and of a kind the maintainers have merged four times before. Its weakness is reach: it matters only to code that sorts slices of list columns by a single key. The ranking below is close at the top (56, 53, 51, 50, 50), so the choice also rests on the ecosystem decision, not on three points of score.

## How to read this report

- **Verified** means an agent read the page or code, or ran the command, and an independent skeptic agent then re-checked it. **Measured** numbers come from runs on the shared 4-vCPU machine described in `../benchmarks/environment/environment.md`; counts and byte totals are deterministic, wall-clock timings from the research waves are indicative only because other agents were running. **Inferred** and **unverified** statements are marked as such in the dossiers.
- Scores use the weights from the mission brief. The numbers shown are the skeptic's corrected scores, not the investigator's own, except where a note says the lead changed them. Penalties are listed separately. No acceptance probability is given anywhere, because none can be known.
- GitHub was read through a page summariser, which can drop comments. Competing-work searches list what was searched; absence of evidence is not proof.
- Nothing in this report has been posted, filed or submitted anywhere.

## Scoring weights

| Criterion | Weight |
|---|---|
| Production user impact | 18 |
| Measurable performance benefit | 15 |
| Technical depth | 12 |
| Maintainer demand | 12 |
| Reproducibility | 10 |
| Feasibility | 10 |
| Long-term ownership | 8 |
| GSoC relevance | 7 |
| Portfolio value | 5 |
| Reviewability | 3 |
| **Total** | **100** |

Penalties applied where found: active competing pull request or claim, unclear maintainer interest, missing or unreliable benchmarks, hardware we do not have, compatibility risk, unclear requirements. A conflict with a project's AI or contribution policy excludes the opportunity from agent-prepared work; it is not a point penalty.

## Coverage

- **Repositories screened: 83** entries (81 distinct repositories) across eleven domains: Apache query engines, Apache big-data systems, table formats and storage, analytical engines, distributed computing, orchestration, AI inference, ML infrastructure, cloud platform, observability, and emerging projects. Table: `repository-inventory.md`. Policies: `contribution-policies.md`.
- **Candidate opportunities from screening: 46**, each checked for competing work (`competing-work.md`).
- **Deeply evaluated: 16 opportunities in 15 repositories** (apache/calcite, apache/arrow-rs, apache/airflow, dagster-io/dagster, huggingface/datasets, huggingface/tokenizers, pola-rs/polars, zarr-developers/zarr-python, apache/pinot, apache/spark, apache/datafusion-ballista, ray-project/ray, delta-io/delta-kernel-rs, kubernetes-sigs/karpenter, vortex-data/vortex). Each was reproduced locally at a pinned upstream commit by one agent and then attacked by a second, independent agent. Result: 7 confirmed, 9 weakened, 0 refuted; every score went down on checking, by 4 to 10 points.
- **Own profiling: 6 unreported performance problems** found in arrow-rs (`raw/C-arrow-rs-hunt.md`); two more were dropped because a maintainer already owns them.
- **Qualified opportunities listed here: 24** (the selected contribution, 16 dossiers, 5 further hunt findings, and 2 unscored findings that surfaced during evaluation).
- **Initial leads: 6**, all re-validated, none suitable as a primary target.
- Agents used: 19 in the screening wave, 34 in the deep-evaluation wave, plus the investigation and review waves for the selected contribution. Models: orchestration by the session model; workers on Claude Opus 5.6 at high effort, as requested. No GPU, paid API or cloud resource was used.

## Top 10

| Rank | Opportunity | Repository | Score (subtotal + penalties) | Availability | Skeptic verdict | Readiness |
|---|---|---|---|---|---|---|
| 1 | [`sort_to_indices` on a sliced List or ListView ranks the parent's whole child array](https://github.com/apache/arrow-rs/blob/11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a/arrow-ord/src/sort.rs#L564-L605) | apache/arrow-rs | **56** (60 -4) | available | confirmed | Benchmarks complete; independent review pending |
| 2 | [Top-down planning of a 4-table join is ~170x slower with EnumerableMergeJoinRule while the logical search is unchanged](https://issues.apache.org/jira/browse/CALCITE-7903) | apache/calcite | **53** (59 -6) | available | confirmed | Root cause identified (two prototype fixes) |
| 3 | [Extend the TorchFormatter uniform nested-list fast path to the NumPy, JAX and TF formatters](https://github.com/huggingface/datasets/pull/9386) | huggingface/datasets | **51** (55 -4) | available | confirmed | Reproduced (prototype measured) |
| 4 | [Pickling for large LazyFrames way slower than for DataFrames (regression: frame bytes written as msgpack integers)](https://github.com/pola-rs/polars/issues/25707) | pola-rs/polars | **50** (54 -4) | ask_first | confirmed | Reproduced (no patched build yet) |
| 5 | [Dictionary-shaped takes decode every row of FoR, ALP and ZigZag values](https://github.com/vortex-data/vortex/issues/12071) | vortex-data/vortex | **50** (53 -3) | ask_first | confirmed | Reproduced (22-line prototype) |
| 6 | [Stop re-validating CronFreshnessPolicy (up to 1000 cron ticks sampled) on every deserialization](https://github.com/dagster-io/dagster/issues/34675) | dagster-io/dagster | **49** (54 -5) | available | weakened | Reproduced (prototype passes 276 targeted tests) |
| 7 | [Skip null rows inside every scan filter (part 2); build expression-filter bitmaps in order (part 4)](https://github.com/apache/pinot/issues/20465) | apache/pinot | **49** (57 -8) | ask_first | weakened | Reproduced on released jars (master not built) |
| 8 | [[1.0.0 / 1.0.1] RSS stays high after encoding a single long string](https://github.com/huggingface/tokenizers/issues/2927) | huggingface/tokenizers | **49** (55 -6) | available | confirmed | Reproduced (local prototype) |
| 9 | [`to_thread` is slow: V2Codec makes a thread round trip per chunk even with no codec work (regression since 3.3.0)](https://github.com/zarr-developers/zarr-python/issues/4293) | zarr-developers/zarr-python | **47** (52 -5) | ask_first | confirmed | Reproduced (patch measured) |
| 10 | [Nested NULLIF or BETWEEN over foldable operands takes exponential time to optimize](https://issues.apache.org/jira/browse/SPARK-62350) | apache/spark | **46** (54 -8) | ask_first | weakened | Reproduced (prototype passes 379 Catalyst tests) |

## Top 3 to act on now, and the one primary contribution

1. **arrow-rs: sort of sliced lists** (this report's first entry). State: Benchmarks complete; independent review pending. Next step is the owner's: read the patch, rerun it, and decide whether to file the issue. Package: `../implementation/arrow-rs-sort-sliced/`, `../pull-requests/arrow-rs-sort-sliced/`.
2. **CALCITE-7903** (top-down optimizer explores 3.6 times more with the default join rules). The analysis and two prototype patches exist; the right first move is a Jira comment with the measurements, asking which direction the maintainers prefer. Calcite has no AI restriction on file, but the same disclosure applies.
3. **arrow-rs: sort of dictionaries with many unused values.** A working prototype exists (`../investigations/arrow-rs-sort-sliced/dict/`): compact the dictionary when it has at least four values per row. It needs a threshold discussion and should follow the first pull request, not accompany it.

Held in reserve: huggingface/datasets formatters (score 51, available) and the four other arrow-rs findings from our own profiling.

## Separate ratings for the top 10

| Rank | Opportunity | Difficulty | Impact | Evidence confidence | Effort (person-days) | Maintenance burden | Review complexity | Community alignment |
|---|---|---|---|---|---|---|---|---|
| 1 | arrow-rs-sort-sliced | Low to medium | Medium | High | Agent work done; 2-4 for the owner | Low | Low | Medium to high: four fixes of the same class merged in 2025 and 2026; no maintainer has seen this one yet |
| 2 | calcite-7903 | High | Low to medium | High | 8-12 (3-4 for option A alone) | Medium | High | Medium: reporter was asked to log it; no maintainer reply since |
| 3 | hf-datasets-formatters | Low | Medium | High | 1-3 | Low | Low | Medium: a maintainer hinted at this follow-up, but the project prefers to write most changes itself |
| 4 | polars-25707 | Medium | Medium | High for sizes, medium for timings | 3-5 | Low | Medium | Low to medium: labelled low priority; no agreed design |
| 5 | vortex-12071 | Medium | Low | High | 4-6 | Low | Medium | Medium to high: maintainer-filed issue; a maintainer's open pull request already uses the same guard |
| 6 | dagster-34675 | Low | Medium | High | 1-2 | Low | Low | Medium: a maintainer suggested this approach 14 months ago; the new issue is untriaged |
| 7 | pinot-20465 | High | Medium | Medium | 8-12 or more | Medium | High | Medium: the maintainer planned these parts himself and invited nobody |
| 8 | tokenizers-2927 | Medium | Medium to high | High | 2-4 | Low | Medium | Medium: the maintainer fixed the sister issue himself and closed an outside draft |
| 9 | zarr-4293 | Low | Medium | High for counts | 1-2 | Low | Low | Medium: the question of which fix is acceptable has had no answer since October 28 |
| 10 | spark-62350 | High | Medium | High for node counts | 6-9 plus waiting on the reporter | Medium | High | Low to medium: the reporter is a committer who deferred the sibling case |

## Details of the top 10

### 1. `sort_to_indices` on a sliced List or ListView ranks the parent's whole child array

1. **Repository:** apache/arrow-rs
2. **Issue or source:** https://github.com/apache/arrow-rs/blob/11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a/arrow-ord/src/sort.rs#L564-L605 (no upstream issue exists; found by our own profiling)
3. **Status:** Unreported upstream. No issue or pull request describes it (25 tracker searches and one web search on 2026-12-25). Present on main at the pinned commit and in release 60.2.0.
4. **Last checked:** 2026-12-25 (upstream commit `11f2fdb645ef`)
5. **Problem:** `sort_list` and `sort_list_view` rank `array.values()` before sorting the rows. Slicing a List, LargeList, ListView or LargeListView keeps the parent's whole child array, so sorting a slice sorts every child value of the parent: time and memory follow the parent's size, not the slice's.
6. **User impact:** Anyone who sorts slices of a larger list batch by a single list key. Measured: a 4,096-row slice of a 262,144-row parent takes 34 to 41 ms before and 0.38 to 0.45 ms after; sorting 262,144 rows as 128 slices requests 2.70 GB from the allocator before and 29 MB after. In DataFusion 56 this is reached by `ORDER BY <list column>` or `PARTITION BY <list column>` with exactly one key, no LIMIT, over in-memory batches or Arrow IPC batches larger than the batch size, and by partial sorts on unbounded inputs. Scalar and string sorts, multi-key sorts, top-k and Parquet scans are not affected. How often real workloads sort by one list column is not known.
7. **Source files:** `arrow-ord/src/sort.rs` (`sort_list` line 564, `sort_list_view` line 584, `child_rank` line 662); `arrow-ord/src/rank.rs`; `arrow-array/src/array/list_array.rs:415` and `list_view_array.rs:387` (slice keeps the child); `arrow/benches/sort_kernel.rs`.
8. **Existing implementation:** `child_rank(array.values())` assigns every child element a rank with one sort of the child, then each row becomes a slice of ranks and the rows are sorted by comparing those slices. Introduced for lists by #4613 (release 46.0.0, 2023) and for list views by #9347 (release 58.0.0, 2026). FixedSizeList is unaffected because its `slice` slices the child.
9. **Root cause** (confidence: high): `GenericListArray::slice` and `GenericListViewArray::slice` clone the whole child (`values: self.values.clone()`), and `sort_list` / `sort_list_view` pass `array.values()` to `child_rank` without narrowing it to the elements the rows reference. Ranking runs before `limit` is applied, so a limit does not help.
10. **Evidence** (reproduced locally: yes): Reproduced by an independent agent at the pinned commit and again on a quiet machine. Deterministic allocator counts for `List<Int64>` with 0 to 8 values per row: one 4,096-row slice of a 262,144-row parent requests 21,139,088 bytes, the same rows as a compact array 461,748. Sorting the parent in 1, 8, 32 and 128 slices requests 29 MB, 176 MB, 681 MB and 2,697 MB. Profile of the 32-slice case: 99.1% of samples inside `rank`. Raw data: `../benchmarks/raw-results/arrow-rs-sort-sliced/`, `../investigations/arrow-rs-sort-sliced/repro/`.
11. **Proposed investigation:** None needed before submission. Before opening the pull request: repeat the duplicate search, rebase on main, and recheck #12823 and #12434. Open question for maintainers: whether the extra pass for list views is acceptable or list views should be left out.
12. **Possible implementation:** 
  - A. Rank only the child range the rows reference: `offsets[0]..offsets[len]` for lists; lowest start to highest end of the non-empty valid rows for list views. About 20 lines, no new API, no unsafe. Chosen.
  - B. A plus masking the unused values inside the range for list views, which also speeds up the output of `take` and `filter`. Works, but adds a threshold and a special case. Kept as a possible follow-up.
  - C. Compare rows directly with a comparator and drop ranking. Changes the performance of every list sort. Out of scope.
    Recommended: Option A, with the benchmarks as the first commit. Integrated and tested in a local worktree; diffs in `../implementation/arrow-rs-sort-sliced/`.
13. **Benchmark strategy:** Six criterion cases added to `arrow/benches/sort_kernel.rs`: a 4,096-row slice of a 262,144-row parent and the same rows as a compact array, for constant-length lists without nulls, random-length lists with nulls, and random-length list views with nulls. Baseline and candidate binaries were run alternately for ten rounds on an otherwise idle machine, swapping the order each round; every criterion estimate and raw sample is stored. Unsliced, tiny and `take`-shaped inputs were timed with a separate alternating harness, and allocator bytes were counted deterministically.
14. **Correctness risks:** Wrong range arithmetic gives wrong order or a panic; covered by one new test (sliced lists and list views, out-of-order and overlapping rows, empty rows whose offset is outside the range, null rows hiding values, all four option sets, with and without limit), by 11 deliberate breakages that the test catches, and by 1.6 million randomised comparisons against an independent oracle. A valid empty list-view row may have any offset, so it must not be rebased; this was the one trap found. List views that are not slices pay one extra pass over offsets and sizes (about 4.5% on the compact 4,096-row benchmark).
15. **Effort:** Agent work is done. For the owner: 2 to 4 days to read the patch until every line can be explained, rerun the tests and benchmarks, rewrite the issue and pull-request text in their own words, and answer review.
16. **Hardware:** Any x86-64 or aarch64 machine. A quiet machine is needed for timings; allocation counts are deterministic.
17. **Maintainer activity:** No CODEOWNERS file. Recent approvals and merges in arrow-ord came from Jefffrey, alamb and Rich-T-kid; Dandandan comments on sort performance. Four fixes of the same class were merged in 2025 and 2026 (#7996, #11270, #11359, #11360). Maintainers are closing pull requests they take for unattended AI output, including some that disclosed AI use (#12615, #12791), and say they prioritise regular contributors (issue #11808).
18. **Related pull requests:** #7996 (row format, sliced lists), #11359 (cast, same range rule in private helpers), #11360 (take), #11270 (concat), #12184 (`minify` kernel, merged 2026-12-23), #4613 and #9347 (introduced the code), #12823 (open, same file, different function), #12742 (merged 2026-12-18, unreleased: changes how DataFusion would size list slices).
19. **Competing work** (skeptic's independent search): None found. Searches: 25 tracker queries on sort, rank, sliced list, list view and dictionary terms; all 246 open pull-request merge refs listed by changed file; one web search. GitHub Discussions and the mailing list were not searched.
    Availability: **available**. Nobody can have claimed an issue that does not exist. Closest items: #7993 (same bug class in the row format, closed), #11359 (cast, merged), #7992 (open discussion of the `values()` trap; no fix for sort proposed). The one open pull request that touches `sort.rs`, #12823, edits `lexsort_to_indices` and merged cleanly with a trial edit of the list functions. Issue #12434 (convert the sort tests to rstest) could conflict with a new test if its pull request is reopened.
20. **Contribution instructions (first step):** The owner reads and reruns the patch, then files the issue from their own account with the feature form and "I plan to contribute to this feature independently", then opens one pull request with the benchmark as the first commit and the AI usage section filled in. Agents do not post, comment or tag maintainers. Limit: three open non-draft pull requests for contributors without write access; fork CI must be enabled first.
21. **AI policy class:** disclosure_required. See `contribution-policies.md`.
22. **GSoC relevance:** Low. Apache Arrow had no GSoC project in 2024-2026 and a PMC member said in February 2026 that no Arrow implementation planned to take part. The value is for the committer path, not GSoC.
23. **Weighted score:** 60 before penalties (production 6/18 + measurable 12/15 + technical 5/12 + maintainer 5/12 + reproducibility 10/10 + feasibility 9/10 + long-term 6/8 + gsoc 1/7 + portfolio 3/5 + reviewability 3/3); penalties -4; **net 56**.
    - -3: No maintainer has seen or asked for this; first-time contributor in a project that is closing suspected AI pull requests
    - -1: Compact list views get about 4.5% slower in the new benchmark
24. **Confidence:** high for the defect and the fix; low for how many users meet it. Skeptic verdict: confirmed.
25. **Reasons against:** Narrow audience: one list sort key on sliced input. No maintainer has asked for it. A first-time contributor with AI-assisted work may be closed unread unless the owner clearly owns the text and the discussion. arrow-rs #12742 will, once released, make DataFusion copy most narrow list slices before sorting, which removes part of the downstream effect (inferred from the size formula, not run).

**Skeptic's corrections:** 
  - The first design note indexed every list-view row with `offset - min`; the reproduction agent showed that a valid empty row can have an offset outside the range, which would underflow or panic. Fixed in the design and covered by the test.
  - Early timings from the research waves (for example 46 to 49 ms for the sliced case) were taken while other agents were building; the figures here come from the quiet-machine run.
  - The first-wave report suggested a DataFusion effect without measuring it. It has now been measured and is narrow: one list key, no LIMIT, sliced input.

**Lead's note:** Scores are the lead's, set on the same scale the skeptic agents used for the other entries; this entry did not go through the same dossier-and-skeptic pair but through a dedicated reproduction, two independent implementations, a quiet-machine benchmark and an adversarial review (`../reviews/arrow-rs-sort-sliced/`).

Files: `../investigations/arrow-rs-sort-sliced/repro/REPORT.md`, `../investigations/arrow-rs-sort-sliced/downstream/REPORT.md`.

### 2. Top-down planning of a 4-table join is ~170x slower with EnumerableMergeJoinRule while the logical search is unchanged

1. **Repository:** apache/calcite
2. **Issue or source:** https://issues.apache.org/jira/browse/CALCITE-7903
3. **Status:** Open, Major, unassigned, 0 comments, last updated 2026-10-29, no linked PR or commit. CALCITE-4542 (PR #5344, merged Dec 11) already cut planning CPU on main about 6x, but the memo did not shrink. Nobody has said so on the issue.
4. **Last checked:** 2026-12-25T00:41Z (upstream commit `febe25f6ead891eb735466d10a4164e608762980`)
5. **Problem:** With top-down optimization and join commute on, EnumerableMergeJoinRule grows the memo of a 4-table chain join 46x (1,757 to 80,812 RelNodes on main). The logical search is the same and the final cost differs by 0.0024%.
6. **User impact:** Only users who enable both calcite.planner.topdown.opt and calcite.enable.join.commute; both are off by default. The default configuration makes 749 rels for the same query. The driver-level cause probably affects other top-down conventions too (inferred, not tested).
7. **Source files:** Under core/src/main/java/org/apache/calcite: plan/volcano/RelSet.java:193-258; plan/volcano/TopDownRuleDriver.java:611-616, 882-945; adapter/enumerable/EnumerableConvention.java:56-72; EnumerableMergeJoin.java:312-356; EnumerableMergeJoinRule.java:93; EnumerableLimitRule.java:70
8. **Existing implementation:** RelSet.addConverters adds one Sort per (delivered order, required order) pair. DeriveTrait.derive visits every delivered subset, including those delivered only because a parent asked. EnumerableMergeJoin derives from both inputs and accepts any key permutation.
9. **Root cause** (confidence: high): (A) About 70% of the memo is Sort enforcers over inputs already sorted another way, which EnumerableSort cannot exploit. (B) Orders that exist only because a parent requested them are marked delivered, then derived by every other parent and requested from the sibling input, multiplying key permutations. A throw-away patch confirmed each cause.
10. **Evidence** (reproduced locally: yes): 1.42.0 matches the reporter exactly: 2,953 subsets, 77,971 rels, 61,514 limit-rule firings. Main: 80,812 rels, 17-18 s CPU versus 100-111 s on 1.42.0. Prototypes on main: A 23,714 rels/9.2 s, B 3,374/5.1 s, A+B 2,687/5.0 s, no merge join 1,757/4.4 s; best cost unchanged by A and B. Shared machine: timings indicative, counts deterministic.
11. **Proposed investigation:** Get memo counts on TPC-H and TPC-DS with top-down planning on; add a test with a custom convention that does not derive traits from metadata; rebuild test resources in the local clone (top-down is still switched on there); wait for the 1.43.0 release before any planner pull request.
12. **Possible implementation:** 
  - A minimal: EnumerableConvention.enforce sorts the unordered subset; Enumerable only, partial cure.
  - B broader: TopDownRuleDriver derives only from natively delivered orders; largest gain, shared driver.
  - C architectural: key-set order requests or logical pruning (CALCITE-4920); months, stalled since 2021.
    Recommended: Offer A and B in one short Jira comment and let maintainers choose; submit them as separate changes. Prefer B (the actual cause) if they accept a driver change; otherwise A alone, stated as partial. Leave out the EnumerableLimitRule predicate and derive-prefix tweaks: they barely change the memo.
13. **Benchmark strategy:** JUnit test asserting a memo bound, plus a new ubenchmark JMH class for chain and star joins of 3-5 tables. Report rels, subsets, firings, allocations and time with variance, as in PR #5448. Show plan and cost parity with top-down on. Use several query shapes, not one.
14. **Correctness risks:** Best cost of any required subset must not rise. Costs matched in 24 matrix cases; 420 targeted tests passed by default. With top-down on (613 tests, 27 failing on main today), A breaks one more test and B changes one plan. B's is a row-cost tie; A's is inferred. Full core suite not run.
15. **Effort:** 8-12 for A and B including learning the driver; 3-4 for A alone. Expect 3-8 calendar weeks for review.
16. **Hardware:** Any 4-core machine with a JDK. Memo counts are deterministic.
17. **Maintainer activity:** Mihai Budiu does most merges and first responses; Konstantin Orlov gave the substantive driver review. Six comparable PRs: first human response same day for 5, 15 days for 1. Substantive review of the driver PR took 50 days. Five merged, one closed as not worth it.
18. **Related pull requests:** #5344 (CALCITE-4542, merged Dec 11, cut the time), #5372 (CALCITE-7902, merged Dec 17, no effect here), #5448 (merged), #5449 (closed), #3414 and #2630 (open, old, not competing)
19. **Competing work** (skeptic's independent search): 
  - No competing work found. The issue is still open and unassigned with 0 comments and no linked PR (Jira REST and HTML, re-fetched), and upstream main is still febe25f6.
  - Searches run on apache/calcite PRs: newest 25 open PRs; "collation" updated since Aug; "volcano" updated since June; "topdown" (first 25 of 32); "RelSet OR join commute OR memo" since Sept (first 25 of 31); open "enumerable planning"; author:joooger. Also a Jira text search (newest 40 of 146 hits, by title), dev@ threads for Oct-Dec, and git log on the relevant files.
  - The reporter's Oct 29 dev@ mail, read in full, claims only CALCITE-7902.
  - Prior art the dossier does not cite:
  - CALCITE-4097 (https://github.com/apache/calcite/pull/2051, fixed in 1.24.0) removed unnecessary trait requests in the same DeriveTrait.derive code. It is the best precedent for option B.
  - CALCITE-2970 (https://issues.apache.org/jira/browse/CALCITE-2970): Haisheng Yuan objected that a sort-only change "doesn't solve the issue fundamentally". The same could be said of option A.
  - CALCITE-3896 (https://github.com/apache/calcite/pull/1953) is the original top-down trait request design.
    Availability: **available**. Jira REST: no assignee, no comments. Reporter Andrey Minogin claimed and fixed only sibling CALCITE-7902. GitHub PR searches (7903; TopDownRuleDriver; merge join collation planner; enforcer/EnumerableSort/EnumerableMergeJoin; author:minogin) found nothing for this issue. Ask the reporter on Jira first, as a courtesy.
20. **Contribution instructions (first step):** Human gets an ASF Jira account and contributor status (email jira-requests@calcite.apache.org), then posts one short comment in their own words: findings, one table, one design question. Self-assign after a reply. ASF guidance recommends an AI trailer; also disclose in the PR description. No agent posting. Volume and verbosity triggered a "slop"/ban thread in September 2026.
21. **AI policy class:** none_found. See `contribution-policies.md`.
22. **GSoC relevance:** Weak. No CALCITE issues carry gsoc or mentor labels, dev@ search found only 2016 and 2018 threads, and our earlier report found no Calcite project for 2024-2026. The ASF umbrella exists, but a mentor would have to be found.
23. **Weighted score:** 59 before penalties (production 4/18 + measurable 10/15 + technical 11/12 + maintainer 4/12 + reproducibility 10/10 + feasibility 8/10 + long-term 5/8 + gsoc 1/7 + portfolio 4/5 + reviewability 2/3); penalties -6; **net 53**.
    - -3: Unclear maintainer interest: no maintainer has replied on the issue; only a generic request to log a bug
    - -3: Compatibility risk: plans move on cost ties, and option B changes a search driver shared with third-party conventions
24. **Confidence:** high. Skeptic verdict: confirmed.
25. **Reasons against:** Two non-default flags; most of the slowdown already gone on main; no maintainer has confirmed it is a bug; B changes shared search behaviour that few can review; plans move on cost ties; evidence is synthetic joins, no TPC-DS memo numbers; low tolerance for long AI-assisted write-ups.

**Skeptic's corrections:** 
  - 1. Lower the total from 61 to 53 (59 less 6). Demand was scored 6, but the rubric caps it at 5 when no maintainer has spoken; impact, benefit, feasibility, ownership and portfolio were also slightly high.
  - 2. Fix the release note: 1.43.0 has a release manager (Zhen Chen) and a proposed freeze of main on 12/26. Post the Jira comment when ready, but hold any planner PR until after the release.
  - 3. Cite CALCITE-4097 as precedent for option B, and expect the CALCITE-2970 objection ("doesn't solve the issue fundamentally") against option A alone.
  - 4. State the time gain as roughly 3x on main, indicative and including JVM start, and lead with the exact memo counts. Say plainly that both non-default flags are needed at 4 tables.
  - 5. Before proposing B, add a test with a custom convention whose rels do not compute traits from metadata, and get TPC-H or TPC-DS memo numbers. Also rebuild test resources in /home/user/upstream/apache__calcite: the built saffron.properties still has top-down switched on.

**Lead's note:** Best candidate found on a public tracker: clean ownership, deep optimiser work, exact counts. It ranks second because it needs two non-default flags, GSoC relevance is weak, and Calcite reviewers reacted badly to long AI-assisted write-ups in September 2026. It is the recommended complementary track, started only after the Arrow work is in review.

Files: `dossiers/calcite-7903.md`, `dossiers/calcite-7903.verify.md`.

### 3. Extend the TorchFormatter uniform nested-list fast path to the NumPy, JAX and TF formatters

1. **Repository:** huggingface/datasets
2. **Issue or source:** https://github.com/huggingface/datasets/pull/9386
3. **Status:** PR #9386 (torch only) merged Dec 23 and closed issue #9363. No follow-up issue or PR exists. No assignees. Newest commit in src/datasets/formatting is #9386, so there is no indirect fix.
4. **Last checked:** 2026-12-24T22:58Z (upstream commit `adb6f8cb62607f6f13440a474a4b02877f81fc72`)
5. **Problem:** After map or similar steps on an IterableDataset, or from a generator, values reach the formatter as Python lists. The NumPy, JAX and TF formatters then convert every scalar separately and stack at each level.
6. **User impact:** Streaming tokenization or image lists with with_format numpy/jax/tf. Arrow-backed and map-style data mostly avoid the path. Formatting dominated runtime in my IMDB test. Real but narrower than torch.
7. **Source files:** src/datasets/formatting/np_formatter.py:85-103; jax_formatter.py:134-154; tf_formatter.py:89-109; torch_formatter.py:95-128 (helper to share); formatting.py:443 (TensorFormatter); callers iterable_dataset.py:1594-1620, 2681-2693, 3195-3213; tests/test_formatting.py:1080-1148
8. **Existing implementation:** Torch only: _get_uniform_primitive_spec requires a non-empty, rectangular list whose leaves are all exactly int, float or bool, then makes one torch.tensor call. A local 13-line prototype for the other three exists (prototype.diff); it is a feasibility check, not a submission.
9. **Root cause** (confidence: high): _recursive_tensorize recurses into every list element (np:98, jax:149, tf:104). Each scalar pays for map_nested, _tensorize checks and an array allocation, then _consolidate checks and stacks per level.
10. **Evidence** (reproduced locally: yes): _tensorize calls for a 3x64x64 list: 12,288 on main, 1 with prototype. Min times: NumPy 17.7 to 0.66 ms, JAX 381 to 15.5, TF 164 to 2.2. IMDB tokenize stream: NumPy (1,000 rows) 3.24 to 1.49 s, JAX (100) 4.59 to 0.28 s, TF (200) 3.08 to 0.28 s. Timings indicative only: load reached 11 on 4 vCPUs.
11. **Proposed investigation:** Re-measure on an idle machine with a real streaming dataset; run the torch formatter tests because the shared helper moves; re-check for a pull request from the maintainer or the earlier asker just before any public step.
12. **Possible implementation:** A: move helper to TensorFormatter, one _tensorize(list) call, per-backend result check. B: also route JAX through ndarray with range and dtype handling, plus TF strings. C: keep Arrow/ndarray data through IterableDataset.map (maintainer design decision).
    Recommended: Option A. NumPy: accept only if result dtype equals np.dtype(leaf type), or is numeric when a dtype kwarg is set. TF: fall back when int64 is inferred. JAX: jnp.array(list), declaring the weak_type change. NumPy-only first is a safe fallback scope.
13. **Benchmark strategy:** Streaming tokenization script (IMDB, map, with_format) before/after on an idle machine with hardware stated, plus call counts and no-regression lines for mixed, ragged and string lists. The repo's benchmark_iterating.py covers only map-style datasets, so it is just a regression check.
14. **Correctness risks:** #9386's guard is insufficient. NumPy [1, 2**63] would become float64; TF [1, 2**40] would become one int64 tensor. JAX results lose weak_type, changing promotion with uint8/bfloat16, though matching map-style output. Pre-converting via ndarray turns NumPy floats into float32 and silently wraps JAX overflow. Relocated torch helper and Windows NumPy 1.x untested.
15. **Effort:** 1.5-3 for all three backends; about 1 for NumPy only. CPU laptop suffices. (Inferred)
16. **Hardware:** CPU laptop with NumPy, JAX and TensorFlow installed.
17. **Maintainer activity:** lhoestq reviews and merges this area; no CODEOWNERS. First lhoestq response on six merged PRs: 1, 3, 6, 13, 18, 61 days (median 9.5; biased to merged PRs). #9192, #9049 and #8876 have had no maintainer review for 27-63 days. 834 PRs are open.
18. **Related pull requests:** #9386 (torch, merged); #7787 reverted by #7961 (torch formatter optimisation dropped device kwargs); #8665 merged; open and nearby: #8519, #8504, #8501, #8470, #8562 (NumPy dtypes), #9049 (Arrow extraction), #8445 (JAX), #8639 (dtype docs/tests)
19. **Competing work** (skeptic's independent search): 
  - None found. PR searches:
  - created since Dec 23: all 11
  - updated since Dec 22: 25 of 32 seen
  - "formatter": first 25 of 52
  - "per-element OR np_formatter OR jax_formatter OR tf_formatter": 25 of 26
  - open "tensorize OR formatter performance speed": 10
  - open "with_format IterableDataset numpy/jax/tensorflow": 4
  - by author lhoestq and tongping
  - I also checked issues created since Dec 15 (12) and the last 30 commits in src/datasets/formatting (newest is #9386). Upstream HEAD is still adb6f8c. suraajsamanta's public fork has only main and the merged torch branch. The branches page of jinsunghub/datasets returned 404.
  - Nearby work not in the dossier:
  - https://github.com/huggingface/datasets/pull/9197 (open): on Dec 23 lhoestq asked its author to implement _iter_arrow for rename/remove. That would narrow how often lists reach the formatter, but would not fix map.
  - https://github.com/huggingface/datasets/pull/9310 and /9308: uint64 for NumPy and JAX. Both were closed when the author deleted the fork, with no maintainer comment.
  - Unpushed work is invisible. jinsunghub asked about these exact formatters on Dec 17 and is the likeliest competitor.
    Availability: **available**. Eight PR searches (9386, 9363, recursive_tensorize, tensorize, NumpyFormatter, JaxFormatter, "formatter nested lists fast path", "numpy jax tf"), both people's PR lists, and PRs opened since Dec 23: nothing competing. On Dec 17 jinsunghub said they wanted #9363 and asked about covering these formatters; they have 0 PRs. Race risk is real.
20. **Contribution instructions (first step):** Human runs a documented workflow, then opens one short standalone PR quoting lhoestq's review remark, stating how the slowdown was met, with before/after numbers and hardware. No claim comments. "Issue first" is the cautious alternative but then needs maintainer approval. AI may help with code; the human must explain everything. Static-analysis-only PRs are unwelcome.
21. **AI policy class:** permissive. See `contribution-policies.md`.
22. **GSoC relevance:** Hugging Face is not in the 2026 GSoC organisation list (183 checked). A "Hugging Science" 2026 guidance page exists but shows no acceptance and does not name this library. Nothing found for 2027.
23. **Weighted score:** 55 before penalties (production 6/18 + measurable 11/15 + technical 3/12 + maintainer 8/12 + reproducibility 10/10 + feasibility 9/10 + long-term 2/8 + gsoc 1/7 + portfolio 3/5 + reviewability 2/3); penalties -4; **net 51**.
    - -2: Compatibility risk: JAX arrays lose weak_type, which changes dtype promotion for some users
    - -2: Race risk: public maintainer hint, another person already asked about these formatters, and the project allows no reservation
24. **Confidence:** high. Skeptic verdict: confirmed.
25. **Reasons against:** lhoestq may do it himself (project prefers that); someone else may be faster; may read as an AI formatter tweak, and he reverted one here before; JAX weak_type change; few JAX/TF streaming users; no real workload behind it; may sit in the queue.

**Skeptic's corrections:** 
  - 1. Use a total of about 51 (55 minus 4), not 58. Impact, benefit, depth, demand, feasibility, ownership and reviewability were each one point generous. GSoC was not re-checked.
  - 2. Prefer a NumPy-only first PR. If all three backends are wanted together, open an issue first and state the JAX weak_type change up front.
  - 3. Replace "documented workflow" with a real dataset run by the human. No streaming example exists in the docs for these formats.
  - 4. Quote end-to-end gains with the caveat that input was in memory, and re-measure on an idle machine with real streaming. Call counts are the solid evidence.
  - 5. Before any public step, re-check for a PR from jinsunghub or lhoestq, and run the torch tests, since the shared helper moves.

**Lead's note:** Good small change, but in a project with no contributor ladder and no GSoC route. Outside the chosen ecosystem, so it is not scheduled.

Files: `dossiers/hf-datasets-formatters.md`, `dossiers/hf-datasets-formatters.verify.md`.

### 4. Pickling for large LazyFrames way slower than for DataFrames (regression: frame bytes written as msgpack integers)

1. **Repository:** pola-rs/polars
2. **Issue or source:** https://github.com/pola-rs/polars/issues/25707
3. **Status:** Open; labels accepted, P-low, performance, A-serde. No assignee, project or linked PR. Last activity 2 Jun 2026 (LoicEm). No fix in the history of serializable_plan.rs up to main on 24 Dec.
4. **Last checked:** 2026-12-24T23:13Z (upstream commit `09801af683a14848180c37bd8a3166f6703ba6e5`)
5. **Problem:** Pickling or serializing a LazyFrame that holds in-memory data is far slower than pickling the same DataFrame, and up to 1.5x larger. This is a regression first seen here in 1.36.1; 1.35.2 was close to DataFrame speed. Nobody has noted that on the issue.
6. **User impact:** Affects LazyFrames embedding large frames that cross processes: pickle, serialize(), and Polars Cloud, which uses the same serializer (verified in source). File-backed scans embed no data and are unaffected. Real but narrow; maintainers call it "very low priority".
7. **Source files:** crates/polars-plan/src/dsl/serializable_plan.rs:782-842; dsl/plan.rs:20-26,338-437; dsl/scan_sources.rs:55; crates/polars-core/src/serde/df.rs:159-190; crates/polars-utils/src/pl_serialize.rs; crates/polars-buffer/src/buffer.rs:428-457; py-polars/tests/unit/lazyframe/test_serde.py
8. **Existing implementation:** DataFrameSerdeWrap writes the frame to IPC bytes, then collect_seq over &[u8] chunks (limit u32::MAX), and reads back Vec<Vec<u8>>. The plain DataFrame serde impl already does it properly with serialize_bytes and deserialize_map_bytes.
9. **Root cause** (confidence: high): serializable_plan.rs:818 serializes &[u8] chunks as integer sequences: one msgpack integer per byte, two bytes when >=128. Line 827 decodes element by element. Introduced by PR #25190 (Nov 2025), which chunked frames to fix the 4 GiB bug #25040; py-1.35.2 used serialize_bytes.
10. **Evidence** (reproduced locally: yes): PyPI wheels, 80 MB random f64. 2.2.0: size 1.499x, dumps 11.0x, loads 21.8x DataFrame; 1.35.2: 1.000x, 1.7x, 2.2x. 100k u8 rows: 100,673 bytes at value 127, 200,673 at 128. Timings noisy (load 13-17 on 4 vCPU); sizes deterministic. No patched Polars built.
11. **Proposed investigation:** Build a patched Polars and measure encode peak memory; nobody has yet. Confirm the regression shipped in 1.36.0.
12. **Possible implementation:** 
  - A minimal: serialize_bytes per chunk, read with deserialize_map_bytes; decode peak heap rises 134 to 214 MB in the model.
  - B broader: A plus roughly 16 MiB default chunks; decode peak 114 MB.
  - C architectural: frames outside msgpack or pickle-5 out-of-band buffers; breaks the format.
    Recommended: Option B, about 30-60 lines with tests. Raise the same defect in ScanSources::Buffers (scan_parquet(bytes) serialized at 1.49x) and let maintainers scope it; it needs chunking too, because rmp truncates byte lengths to u32. Expect roughly 1.35.2 speed, not DataFrame parity.
13. **Benchmark strategy:** No serialization benchmark exists in the repo. Put a before/after table in the PR: release builds of main and branch, plus 1.35.2 and DataFrame. Cases: random f64, small ints, strings with nulls, self-join, 10 MB to 2 GB. Report bytes, dumps, loads, peak RSS.
14. **Correctness risks:** Unmodified 1.36.1 and 2.2.0 wheels read the proposed format (8 cases each), correcting wave one. Preserve: no chunk over u32::MAX, equal chunk lengths, frame dedup, flags, empty frames, identical JSON, deterministic output. Schema hash should not change (inferred). Peak memory needs a real build. Cloud consumers unverified.
15. **Effort:** 3-5 days, including the first Polars build and make test. Docs recommend at least 8 GB RAM; no GPU. A test above 4 GiB needs more memory than this machine offered.
16. **Hardware:** At least 8 GB RAM for the build; a test above 4 GiB needs more memory than this machine has.
17. **Maintainer activity:** CODEOWNERS for crates: ritchie46, orlp, c-peters. Closest expert: nameexhaustion (wrote #25190, #20641). Seven hand-picked outside first PRs: first human review in 0-2 days; five merged (1-33 days), two closed with a link to the first-time rules.
18. **Related pull requests:** #25190 (origin), #24852 (frame dedup), #20641 (earlier DataFrame serialization fix), #28568 (in-memory buffers), #25780 (deterministic output). Open and nearby but not competing: #31740 (Arrow union serde).
19. **Competing work** (skeptic's independent search): 
  - No competing work found. The dossier missed one useful fact: LoicEm has a fork (https://github.com/LoicEm/polars) with a single branch, main. Its head d127ffdc is an ordinary upstream commit of 2 Jun 2026 (#27835), the day of the offer, so nothing has been pushed there in almost 7 months. Local work stays invisible.
  - Searches run:
  - PRs: "serialize_bytes OR DataFrameSerdeWrap OR serializable_plan" (2, both merged 2025); open "pickle" (4, unrelated); open label:A-serde (0); "serialization slow LazyFrame" updated since June 2026 (2, Delta/Iceberg); open by nameexhaustion + serialize (1, Delta); open by title "rmp_serde OR IPC LazyFrame" (0); author LoicEm (0).
  - All 22 A-serde issues; one web search.
  - Commit histories of serializable_plan.rs, pl_serialize.rs and buffer.rs, plus the last 35 commits on main. main is still 09801af and the encoding block is unchanged.
  - Limits: hallmeier/polars could not be read anonymously. The file list of open PR #31740 (Arrow union serde) could not be read; its description does not touch this encoding.
    Availability: **ask_first**. LoicEm, 2 Jun 2026: "I would be happy to give it a try !" No reply, 0 PRs. PR searches by issue number, "pickle LazyFrame", "serialize DSL" and open serde/msgpack, plus LoicEm, hallmeier, ritchie46 and nameexhaustion (first 25 of 58 open), found no competing work. Unpushed work is invisible.
20. **Contribution instructions (first step):** Human personally comments on #25707: acknowledge LoicEm's offer, state the cause, ask about chunk size and DSL_VERSION. Agents may never interact with the repo. AI code is allowed for accepted issues if disclosed and human-verified; PR text must be human-written. First-timers: uncropped `make test` screenshot, one open PR.
21. **AI policy class:** restricts_autonomous. See `contribution-policies.md`.
22. **GSoC relevance:** Polars is not a listed organization in 2024, 2025 or 2026 (Google's API). NumFOCUS is listed each year, but no Polars project under it was looked for. No verified route.
23. **Weighted score:** 54 before penalties (production 6/18 + measurable 11/15 + technical 4/12 + maintainer 6/12 + reproducibility 10/10 + feasibility 8/10 + long-term 2/8 + gsoc 1/7 + portfolio 3/5 + reviewability 3/3); penalties -4; **net 50**.
    - -2: Unclear maintainer interest: P-low, 'very low priority', no agreed design
    - -1: Competing interest: LoicEm's unanswered offer, now almost 7 months old with no work pushed to the fork
    - -1: Compatibility risk: Polars Cloud and other consumers of the payload are unverified
24. **Confidence:** high. Skeptic verdict: confirmed.
25. **Reasons against:** Very low priority for maintainers; LoicEm may still want it; a core developer could fix it in minutes once the cause is posted; peak memory may worsen with option A alone; missing screenshot, undisclosed AI or AI-written prose gets PRs closed.

**Skeptic's corrections:** 
  - 1. Total is 50, not 54 (subtotal 54, penalties -4). Impact, benefit, depth, ownership and portfolio were each one point high; the LoicEm penalty drops from -2 to -1. GSoC was not re-checked.
  - 2. Keep ask_first, but add that LoicEm's public fork shows no work since the day of the offer.
  - 3. Option A alone is not safe on memory: on the real 2.2.0 reader, one-chunk bin raised RSS growth to 712 MB, against 334-439 MB today. 16 MiB chunks brought it to 335 MB. Prefer option B.
  - 4. Limit option B's memory claim to decode, and measure encode peak on a real build.
  - 5. Say the regression shipped in 1.36.0 source, not 1.36.1. Before relying on the speed-up, build a patched Polars; nobody has yet.

**Lead's note:** Polars forbids agents from interacting with the repository and requires human-written pull request text, so only the owner could carry this, after asking on the issue.

Files: `dossiers/polars-25707.md`, `dossiers/polars-25707.verify.md`.

### 5. Dictionary-shaped takes decode every row of FoR, ALP and ZigZag values

1. **Repository:** vortex-data/vortex
2. **Issue or source:** https://github.com/vortex-data/vortex/issues/12071
3. **Status:** Open, opened 2026-11-25 by lwwmanning. No assignee, labels, comments or linked PR; project status "Backlog". Epic #11890 still lists the placement and ratio as an open question.
4. **Last checked:** 2026-12-25T00:39Z (upstream commit `dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1`)
5. **Problem:** A lazy take and a stored dictionary are the same Dict array. For FoR, ZigZag, ALP, ALP-RD and Widen values, the take kernel gathers encoded elements, so decoding runs once per row, not once per distinct value.
6. **User impact:** Small. Dictionary layouts (V1 Shared, V2 SharePlan) and the DuckDB exporter already decode once. In default-written TPC-H/TPC-DS files, 4 of 174 columns reach this code, all FoR; none had ZigZag, ALP or ALP-RD values. FoR saves about 0.2-0.25 ns per row.
7. **Source files:** vortex-array/src/arrays/dict/take.rs:192; dict/vtable/mod.rs:264; dict/block.rs:31; vortex-array/src/patches.rs:1362; encodings/fastlanes/src/for_/compute/mod.rs:24; encodings/zigzag/src/compute/mod.rs:28; encodings/alp/src/alp/compute/take.rs:15; encodings/alp/src/alp_rd/compute/take.rs:17
8. **Existing implementation:** Delta and BitPacked kernels already decode first above 1/8 selectivity. Dict::append_to_builder already decodes values first unless rows are at most 1/16 of values. Only the Dict::execute path lacks the rule. PR #12048's ZigZag-only guard was dropped in review for lack of a benchmark.
9. **Root cause** (confidence: high): TakeExecuteAdaptor::execute_parent always offers codes to the values' kernel, whatever the row count. The kernels re-wrap N gathered elements, which are then decoded. With exceptions, Patches::take_map does a hash lookup per row (about 64% of profile samples). If the kernel declines, Dict::execute already decodes once.
10. **Evidence** (reproduced locally: yes): Baseline vs a 22-line prototype, 65,536 rows, 16 rows per value: FoR 2.3x, ZigZag 2.2x, ALP 2.2x, ALP with 2% exceptions 12.9x, ALP-RD 10x; about 1.5x for simple cases with bit-packed codes. Allocation falls about 3x only for exceptions and ALP-RD. Shared VM: control ranged 0.77-1.14x. No end-to-end run.
11. **Proposed investigation:** Handle or test statistics propagation on the nullable path; drop Widen from the prototype; quote only in-binary ratios.
12. **Possible implementation:** 
  - A: length guard inside the FoR, ZigZag, ALP and ALP-RD kernels.
  - B: opt-in constant on TakeExecute, tested once in TakeExecuteAdaptor.
  - C: cost-based handling that also covers ALP(Dict), the scalar block gather and shared values; overlaps maintainers' work.
    Recommended: Option B for FoR, ZigZag, ALP and ALP-RD when rows exceed values, after a benchmark-only PR. Leave Widen out: it gains little and breaks even at about 2-4 rows per value. Test the length before evaluating codes, which the prototype does not yet do.
13. **Benchmark strategy:** PR 1: Divan benchmark only, under 1 ms per case, codspeed_bench_counts.json updated, about 12 cases at 64, 4, 1 and 0.5 rows per value, including bit-packed codes. PR 2: the change, stacked on it so CodSpeed has a baseline. Ask a maintainer to run the SQL suites; expect flat results.
14. **Correctness risks:** Preserve nulls, dtype nullability, out-of-bounds and fallible-code errors, and no failures from unused values. Statistics propagation on the nullable path needs checking. With the prototype, 2,644 existing tests pass (alp, fastlanes, zigzag, plus vortex-array take/dict/widen). Full workspace tests were not run.
15. **Effort:** 4-6
16. **Hardware:** Ordinary x86-64 machine.
17. **Maintainer activity:** No CODEOWNERS. lwwmanning, robert3005, joseph-isaacs, gatesn and connortsui20 work here. Sample of 6 merged outside PRs (Dec 2026): first human review same day in 5, next day in 1; merged in 0-4 days. Biased towards merged PRs; at least 2 PRs from Dec 22-23 had no review.
18. **Related pull requests:** #12048 (dropped guard), #12225 (fused dict lookups), #11618 (append path), #11098 (V2 sharing), #12625 and #12619 (gatesn drafts), #12434 (open, dictionary selection), #11906, #12577, #13656. None implements this fix.
19. **Competing work** (skeptic's independent search): 
  - No PR implements this for FoR, ZigZag, ALP or ALP-RD, and nobody has claimed the issue. The dossier missed three related PRs:
  - https://github.com/vortex-data/vortex/pull/12823 (joseph-isaacs, open since Dec 4, last commit Dec 15, no human review) is the important one. I read its head. It adds the same rule to the Patched take kernel: `if indices.len() > array.len() { return Ok(None); }`, with the comment "Decode the table once and let the ordinary gather handle the larger output." Its FoR take kernel is unchanged, so it does not take this work. It does show a core maintainer choosing a per-kernel guard and the plain > test, which are two of the issue's open questions.
  - https://github.com/vortex-data/vortex/pull/10422 (merged Nov 29) decodes referenced rows once for OnPair and FSST takes, using an in-kernel ratio.
  - https://github.com/vortex-data/vortex/pull/12674 (open, labelled stale) fuses ALP(Dict(BitPacked)), which overlaps the dossier's ALP(Dict) follow-up lead.
  - Searches run: PRs with "dict" in title, "take" in title, open "dictionary values decode", "patches take", "ALPRD take", open "more indices than", PRs mentioning 11890, the 25 newest PRs, open PRs of vortex-claude[bot] and joseph-isaacs, issues "dictionary take decode", and the last 35 commits on arrays/dict and 30 on encodings/alp/src. I read only the first result page of each, so absence is not proof.
    Availability: **ask_first**. Nobody has claimed it or offered to contribute. PR searches (12071, "#12071", TakeExecuteAdaptor, take FoR ALP ZigZag, dictionary values decode once, open take dict), lwwmanning's 16 open PRs, vortex-claude[bot] PRs and the dict file history show no fix. Search is loose, so absence is not proof.
20. **Contribution instructions (first step):** The human comments on #12071 in their own words with the ratio table, file census and proposed placement, then waits for a reply. There is no claim command. Disclose AI use in the PR description; the human signs the DCO with real name and email. Agent-opened PRs need two human reviewers.
21. **AI policy class:** disclosure_required. See `contribution-policies.md`.
22. **GSoC relevance:** No known route. The first wave found no Vortex organisation in Google's 2024-2026 lists, and my web search found no 2027 sign. The Linux Foundation was a 2026 umbrella, but no Vortex project under it is known.
23. **Weighted score:** 53 before penalties (production 4/18 + measurable 7/15 + technical 6/12 + maintainer 7/12 + reproducibility 9/10 + feasibility 9/10 + long-term 5/8 + gsoc 1/7 + portfolio 2/5 + reviewability 3/3); penalties -3; **net 50**.
    - -3: Unclear maintainer interest: placement and ratio are undecided, the #12048 review called the ZigZag saving likely small, and no query-level effect is expected
24. **Confidence:** high. Skeptic verdict: confirmed.
25. **Reasons against:** No visible query-level gain. The core team or its agent bot could close it in an afternoon. They may prefer shared canonical values (#12625) or compressor changes (#12434). Expanding takes would stop returning encoded arrays, an objection already raised on #12048.

**Skeptic's corrections:** 
  - 1. Add PR #12823 to the dossier and to the human's comment. A maintainer is already using the per-kernel guard with the plain > test, so present options A and B neutrally or lead with A, instead of recommending B.
  - 2. Lead with about 1.4-1.55x (0.2 ns per row) for FoR in the shape real files contain. Label 2.2x as unpacked non-nullable codes and 8-17x as not seen in any written file.
  - 3. Quote only the in-binary ratios; the baseline-vs-prototype table is confounded by a control shift of up to about 1.3x.
  - 4. Before any PR, handle or test statistics propagation on the nullable path, remove Widen from the prototype and rerun the tests.
  - 5. Lower the score from 61 to 53 before penalty, 50 net, and mark it ask_first.

**Lead's note:** Real but small effect (about 1.4-1.55x on the shape real files contain, no query-level effect expected). Ask first because of the maintainer's pull request #12823.

Files: `dossiers/vortex-12071.md`, `dossiers/vortex-12071.verify.md`.

### 6. Stop re-validating CronFreshnessPolicy (up to 1000 cron ticks sampled) on every deserialization

1. **Repository:** dagster-io/dagster
2. **Issue or source:** https://github.com/dagster-io/dagster/issues/34675
3. **Status:** Open since 2026-12-22, unassigned, no comments, label type: bug, status Backlog. Bug present on master 23a6e44c. The issue title is about a memory leak; the CPU cost is the second half.
4. **Last checked:** 2026-12-24T23:11Z (upstream commit `23a6e44cd7c661708ba69044b86fc8af59edff3a`)
5. **Problem:** CronFreshnessPolicy.__new__ always calls get_smallest_cron_interval, which samples up to 1000 cron ticks. This also runs whenever a stored policy is loaded, so the daemon repeats it for every cron policy at each workspace refresh, about once a minute.
6. **User impact:** Only deployments with cron freshness policies; cost is linear in policy count. Extrapolated for 500 policies: about 1.2 s CPU per refresh for daily crons, 18 s for multi-time crons. Also hits webserver location loads and definition import. Not a per-GraphQL-request cost. No production profile exists.
7. **Source files:** python_modules/dagster/dagster: _core/definitions/freshness.py:181-237 (call at 209); _utils/schedules.py:919; _core/remote_representation/code_location.py:747; _core/workspace/context.py:1281; _daemon/controller.py:281. Tests: dagster_tests/freshness_tests/test_internal_freshness.py, scheduler_tests/test_cron_string_iterator.py:1158
8. **Existing implementation:** Samples ticks from now minus 365 days, up to 1000 ticks or 20 years, on both construction and load. Hourly, daily, weekly and monthly crons use fast paths; others go through vendored croniter. __new__ already branches on SerializableTimeDelta versus timedelta.
9. **Root cause** (confidence: high): Validation in __new__ does not separate user construction from deserialization, and each refresh re-fetches and deserializes every location's full snapshot even when the code server is unchanged. Exactly one interval check runs per cron policy per refresh.
10. **Evidence** (reproduced locally: yes): Per load: 2.3 ms daily cron, 36 ms for `0 6,12 * * *`, 83 ms for `0 9 15 * 1`, versus 0.014 ms time window. Refresh against a real gRPC code server, 200 assets: 8.03 s CPU on master, 0.029 s patched; interval checks 200 versus 0. Times indicative (load 11-15); counts deterministic.
11. **Proposed investigation:** Re-run the refresh benchmark with distinct policies; restore the clone to master before any 'before' number; track draft pull requests #34478 and #34481.
12. **Possible implementation:** A: skip the interval check when the bound arrives as SerializableTimeDelta. B: memoize the helper (also fixes definition load: 100 constructions 4001 ms to 41 ms), or compute the UTC interval exactly (prototype matched the sampler on 330 of 330 crons). C: skip refetching when server_id is unchanged; needs design agreement.
    Recommended: Option A alone, with behavioural tests; offer B as a follow-up. Prototype passes 276 targeted tests; on master the new no-sampling test fails as intended. Full suite, ruff and ty not run.
13. **Benchmark strategy:** No in-repo harness found for this area. Put a before/after table in the PR body (precedent #33660): one fast-path cron, one slow-path cron, a time-window control, and refresh_workspace CPU. Add a test asserting no sampling on load rather than a timing test. Re-run on a quiet machine.
14. **Correctness risks:** An invalid stored policy would now load; the evaluator would be lenient, not crash. Passing SerializableTimeDelta directly skips the check. Construction errors and serialized format must not change. Keep the separate timezone-not-passed issue out. Skipping also avoids date-dependent rejection on load, shown only with a contrived cron.
15. **Effort:** 1-2 for option A; 3-5 more for the exact calculation; weeks for option C. A laptop is enough.
16. **Hardware:** A laptop.
17. **Maintainer activity:** gibsondan reviews cron code; jamiedemaria, smackesey and cmpadden approved sampled external PRs. Convenience sample of 8 external PRs, days to first maintainer review: 0, 1, 30, 61, 72, 85, and two unreviewed after 78 and 184. The six reviewed were merged; the two fastest share one established author.
18. **Related pull requests:** #34679 (open, cache only), #32626 (stale-closed; gibsondan requested changes 2025-10-27), #33952 (open, Rust cron, no human review), #32641 and #32250 (merged sampler fixes), #32954 (merged fast path), #34549 (open, cron validity)
19. **Competing work** (skeptic's independent search): 
  - The dossier missed psavalle's open performance PR stack. The author listing showed 28 PRs, none merged.
  - https://github.com/dagster-io/dagster/pull/34478 (draft, opened 2026-11-23, no reviews) adds a compact repository snapshot format that the OSS gRPC client requests by default. From reading its decoder, not running it: identical immutable records in a snapshot are built once. CronFreshnessPolicy qualifies, so identical policies would be validated once per snapshot, and cost would scale with distinct policies rather than assets.
  - https://github.com/dagster-io/dagster/pull/34481 (draft, stacked on #34478, no reviews) speeds up loading of very large code locations. It does not mention cron or freshness.
  - Neither makes option A redundant, because distinct policies, the legacy format and the once-a-minute repeat remain.
  - No PR owns the exact fix. I compared all 588 PR heads numbered 33900 and up with master, and none changes freshness.py. Seven change schedules.py. Of those, only #33952 rewrites get_smallest_cron_interval, and it still samples 1000 ticks. PRs below 33900 were not compared this way. Other searches: open PRs for 'deserialization', 'daemon cpu', 'perf' and 'schedules.py'; PRs since June 2026 for 'freshness'; author lists for officialpm and psavalle; daemon memory/CPU issues; issue #32070.
    Availability: **available**. Reporter mart-j-b-keizer states no intent to fix and has no PRs here. PR searches (34675; CronFreshnessPolicy; get_smallest_cron_interval; open freshness policy, croniter, cron) plus three author lists show no open PR on this change. #34679 fixes only the cache but has a closing reference to the issue. #32626 stale-closed 2026-12-08.
20. **Contribution instructions (first step):** Human comments on #34675: #34679 leaves the validation CPU cost, give own numbers, cite gibsondan's suggestion on #32626, say a small PR follows. If #34679 closes the issue first, open a new one. No claim procedure; bugfixes welcome. No AI rule found; disclosed AI-assisted PRs were merged. Human writes, posts, discloses.
21. **AI policy class:** none_found. See `contribution-policies.md`.
22. **GSoC relevance:** None found. First-wave report lists Dagster with no GSoC organization or accepted project in 2024-2026; a web search today found nothing. Not confirmed on the GSoC site, whose page returned no list.
23. **Weighted score:** 54 before penalties (production 6/18 + measurable 9/15 + technical 3/12 + maintainer 8/12 + reproducibility 10/10 + feasibility 10/10 + long-term 3/8 + gsoc 0/7 + portfolio 2/5 + reviewability 3/3); penalties -5; **net 49**.
    - -3: Active competing work: #34679 closes the issue, draft #34478 would remove the duplicate-policy cost, and #33952 makes each tick cheaper
    - -2: Unclear current maintainer interest: issue untriaged, supporting comment is 14 months old, and external PRs often wait months
24. **Confidence:** high. Skeptic verdict: weakened.
25. **Reasons against:** Sits unreviewed for months; #34679 closes the issue and the CPU cost looks solved; a maintainer or officialpm does it first; gibsondan's first preference was removing sampling entirely; #33952 reduces urgency; impact seen as niche because daily crons cost little.

**Skeptic's corrections:** 
  - 1. Add draft PRs #34478 and #34481 to related work. If #34478 lands, the cost scales with distinct policies, not assets (inferred from its code).
  - 2. Re-run the refresh benchmark with distinct policies and report it beside the identical-policy case.
  - 3. Lead with the daily-cron cost (about 2 ms per policy, 0.44 s per 200) and give the multi-time cron as the heavy case.
  - 4. Describe option A as gibsondan's acceptable alternative; his first preference was removing sampling entirely.
  - 5. The benchmark environment is still patched: restore master before measuring any 'before' number. Net score 49 (54 less 5), against the dossier's 59.

**Lead's note:** Clean and quick, but two draft pull requests would remove much of the cost another way. Outside the chosen ecosystem.

Files: `dossiers/dagster-34675.md`, `dossiers/dagster-34675.verify.md`.

### 7. Skip null rows inside every scan filter (part 2); build expression-filter bitmaps in order (part 4)

1. **Repository:** apache/pinot
2. **Issue or source:** https://github.com/apache/pinot/issues/20465
3. **Status:** Open, label performance, no assignee, no comments, last updated 4 Dec 2026. Part 1 merged as #20464 on 18 Dec, off by default. Parts 2-5 have no PR.
4. **Last checked:** 2026-12-24T23:36Z (upstream commit `959ad281c05a05c678b0774a81ac85d772ff62b4`)
5. **Problem:** With null handling on, a scan on an unindexed nullable column reads the whole segment even when another filter leaves few rows or a LIMIT needs few. Separately, expression filters add matching doc ids to a bitmap one at a time.
6. **User impact:** Affects queries with null handling enabled that combine an unindexed nullable predicate with an index filter or LIMIT. Share of deployments using null handling is unverified. Part 4 affects expression filters that match many rows, with or without nulls.
7. **Source files:** Under pinot-core/src/main/java/org/apache/pinot/core/operator: filter/ScanBasedFilterOperator, BaseColumnFilterOperator, FilterOperatorUtils; dociditerators/SVScanDocIdIterator, MVScanDocIdIterator, ExpressionScanDocIdIterator; docidsets/AndDocIdSet.
8. **Existing implementation:** #20464 added NullSkippingMatcher and a skipNullsInScan flag, used only for dictionary-expression scans on single-value columns. It calls nullBitmap.contains for every row.
9. **Root cause** (confidence: high): BaseColumnFilterOperator.excludeNulls (line 100) wraps the scan in an inner AND that evaluates over the whole segment into a bitmap, so the parent AndDocIdSet (lines 132, 215) never restricts it. Push-down is off by default. Part 4: 23 per-row add calls in processProjectionBlock, plus a throwaway bitmap per 10,000-row block.
10. **Evidence** (reproduced locally: yes): Real single-segment plans on released 1.6.1 jars with prototype overlays, 1M rows; master not built. Index 1/10,000 AND scan: 999,910 entries to 101, 10.0 to 0.8 ms. LIMIT 10: 5.0 to 0.7 ms. Copying the existing per-row matcher made standalone scans up to 5.6x slower. Part 4: 1.1-1.75x on whole queries. Thread CPU time on an overloaded VM, indicative only.
11. **Proposed investigation:** Repeat on a master build with JMH; design the decision at execution time in AndDocIdSet/OrDocIdSet, because the prototype slows three query shapes by up to about 2x.
12. **Possible implementation:** A: pass skipNullsInScan=true everywhere; reject, slows standalone and combined scans. B: fill batches from non-null rows and apply one andNot to candidates; part 4 uses int[] plus addN. C: make AndDocIdSet evaluate the first scan into a bitmap when no index child exists.
    Recommended: Part 2 option B for single-value scans first, multi-value in a second PR, with an explicit decision on two ANDed unindexed scans. Offer part 4 (int[] results, addN) as a small follow-up once #20407 is settled. RangeIndexBasedFilterOperator:108 must stay unchanged, contrary to the first-wave note.
13. **Benchmark strategy:** pinot-perf JMH per kb/skills/bench-compare.md, merge-base against branch. Add a nullable plain-predicate benchmark: null fraction 0.01/10/50%, standalone, index AND scan, scan AND scan, OR, LIMIT, dictionary and raw, push-down NEVER and ALWAYS, with -prof gc and entries scanned. Show the regressing shape.
14. **Correctness risks:** Nulls must stay UNKNOWN under negation; ascending doc ids with a forward-only null cursor; reader contexts closed when no candidates remain; range-index scan stays null-unaware; scan statistics change. Two ANDed nullable scans regress 1.2-1.4x at up to 10% nulls and 1.6-2.5x at 50%. Existing Pinot tests were not run.
15. **Effort:** Part 2: 6-9, plus 2-3 for multi-value scans. Part 4: 1-2. Estimates; needs JDK 25 and ordinary x86 hardware.
16. **Hardware:** JDK 25, ordinary x86-64 machine; JMH on a quiet machine.
17. **Maintainer activity:** gortiz, Jackie-Jiang, xiangfu0 and yashmayya work on this code; no CODEOWNERS file. Hand-picked sample of 6 outside PRs: five got a first human review within 0-5 days and merged in 2-37 days; #20407 had none after 27 days.
18. **Related pull requests:** #20464 (part 1, merged), #19408 and #19589 (AND push-down, merged), #20331 (range index null fix, merged), #20537 (consuming-segment doc ids, merged 23 Dec), #20407 (open, overlaps part 4).
19. **Competing work** (skeptic's independent search): None found. Issue #20465 is open, unassigned, has no comments, names no implementer, and has no help-wanted label. PR searches run beyond the dossier's: gortiz's 25 newest PRs by creation date; SVScanDocIdIterator (first 25 of 63); ScanBasedFilterOperator created after 2026-10-01; open "null handling filter" (25 of 28 read); open "null bitmap"; open "scan iterator performance"; "RoaringBitmapWriter OR addN"; open involves:gortiz (first 25 of 70). Also checked: open issues matching "nullable filter scan", a web search, the 35 newest commits on operator/filter, and the branches of gortiz's fork. His branch spike/lazy-restriction (24 Nov) predates the merge of #19589; I did not read its contents. #20407 is confirmed open with no human review, and it overlaps part 4 (https://github.com/apache/pinot/pull/20407).
    Availability: **ask_first**. No claim or PR for parts 2-5 found. Searched PRs for 20465, ExpressionScanDocIdIterator, null scan filter, "null rows" scan and RoaringBitmap, plus gortiz's 25 latest PRs, his fork's branch names and file history. The issue says each part gets its own PR but not by whom. Open #20407 edits the same method as part 4.
20. **Contribution instructions (first step):** Human comments on #20465 with the measurements and proposed part 2 scope, and asks gortiz whether he has started. No PR before he answers. AGENTS.md: "Do not include `Co-authored-by` trailers that reference AI tools (e.g., Claude, Copilot)." Remove this environment's default trailer; disclose assistance in the PR text. AI prepares locally only.
21. **AI policy class:** permissive. See `contribution-policies.md`.
22. **GSoC relevance:** None verified. No Pinot ticket under gsoc2024-2026 labels (first wave), and a web search found no Pinot entry for 2026 or 2027.
23. **Weighted score:** 57 before penalties (production 6/18 + measurable 8/15 + technical 9/12 + maintainer 8/12 + reproducibility 8/10 + feasibility 7/10 + long-term 4/8 + gsoc 1/7 + portfolio 4/5 + reviewability 2/3); penalties -8; **net 49**.
    - -4: Unclear maintainer interest in outside help: gortiz planned the parts himself, nobody was invited, and a similar offer on #19781 has no visible reply
    - -4: Compatibility risk: the prototype slows scan AND scan, index AND (scan OR scan), and unselective index AND scan, and it changes filter scan statistics
24. **Confidence:** medium. Skeptic verdict: weakened.
25. **Reasons against:** gortiz may do it himself or prefer to improve push-down. Reviewers block on slowdowns, and two ANDed nullable scans regress. Null handling is opt-in, so reach is limited. andRestrictionPushdownMode partly covers it already. Part 4 alone may look like a micro-optimization and conflicts with an open PR.

**Skeptic's corrections:** 
  - 1. Total falls from 60 to 49 (57 minus 8). Impact is capped at 6 because null handling is a non-default query option.
  - 2. Do not present p2c as having a single regressing shape. Index AND (scan OR scan) and unselective index AND scan also regress, up to about 2x. A design that decides at execution time in AndDocIdSet/OrDocIdSet is probably needed, so 6-9 days looks low.
  - 3. Say that andRestrictionPushdownMode=ALWAYS already gives the index AND scan gain without a patch. The benefit is for the default setting only and shrinks if that default changes.
  - 4. Drop or re-measure the part 4 "Index 50%" row: it ran as a scan, so there is no end-to-end evidence for expression filters under an index.
  - 5. Set push-down through QueryContext in the bench, not through SET. Before any PR, repeat on a master build with JMH. Full notes: /home/user/Oss/oss-engineering/research/dossiers/pinot-20465.verify.md

**Lead's note:** Deep work with real gains for the default push-down setting, but the prototype regresses other shapes and the maintainer may do it himself.

Files: `dossiers/pinot-20465.md`, `dossiers/pinot-20465.verify.md`.

### 8. [1.0.0 / 1.0.1] RSS stays high after encoding a single long string

1. **Repository:** huggingface/tokenizers
2. **Issue or source:** https://github.com/huggingface/tokenizers/issues/2927
3. **Status:** Open since 2026-12-24 (zhu-he). No comments, assignee, labels or linked PR; "Backlog" status shown. main still at b54f6462.
4. **Last checked:** 2026-12-24T23:35Z (upstream commit `b54f6462d17b09c387754d32fd86f51db597224e`)
5. **Problem:** In v1, a pooled encode scratch keeps the capacity of the longest input it ever saw until the tokenizer is dropped: about 200 MiB RSS per 6 MiB input, per concurrent encode.
6. **User impact:** Long-lived v1 services that see an occasional very long input. Also hits ordinary English on Llama-2-style tokenizers (no pre-tokenizer): 50 bytes kept per input byte. transformers 5.27.1 still pins tokenizers <0.24, so v1 reach is limited today. On GPT-2 English, 1.0.1 keeps far less than 0.23.2.
7. **Source files:** Under tokenizers/tk-encode/src: tokenizer/pipeline/scratch_pool.rs, tokenizer/pipeline/pre_tokenizer.rs, models/bpe/model.rs, models/bpe/convert.rs, models/bpe/merge_hot_cold_queue.rs, utils/word_cache.rs
8. **Existing implementation:** Lock-free pool of 256 slots (#2917) bounds how many scratches are kept, not their size. Working buffers are cleared and never shrunk, by design.
9. **Root cause** (confidence: high): ScratchGuard::drop pools buffers at peak size (scratch_pool.rs:136-142). Heap profile: entries 144 MiB (convert.rs:192), cold queue 48 (merge_hot_cold_queue.rs:104), symbols 32, spilled ids 24. Separate bug: WordCache::insert stores a word larger than its whole budget (word_cache.rs:213-231); tests miss it because their budget constant is 51x too large.
10. **Evidence** (reproduced locally: yes): At b54f6462, 6 MiB of "a": live heap 8.6 to 256.6 MiB, RSS 12.5 to 207 MiB; four threads 791 MiB RSS. Kept heap is linear, 40-41 bytes per input byte from 64 KiB to 12 MiB. Llama-2 on English: RSS 29 to 252 MiB. Heap figures are deterministic; machine was heavily loaded, so timings are indicative only.
11. **Proposed investigation:** Report live heap and RSS separately; include the four-thread Llama-2 case; re-check the issue immediately before commenting because the maintainer may fix it first.
12. **Possible implementation:** 
  - A minimal: free buffers above a fixed cap on return to the pool; skip caching over-budget words.
  - B broader: A plus a configurable limit or idle-based trim, and lower peak memory.
  - C architectural: cut long texts at safe boundaries (McPatate's stale draft #2637, not ours).
    Recommended: Option A. Local prototype (not for submission as is) cut kept heap from 248 MiB to under 0.1 MiB, with identical id digests on 10 workloads and 295 tk-encode tests passing. The human must write or rework it until every line can be defended.
13. **Benchmark strategy:** tokbench encode before/after with ids verified, tokbench `measure memory` (live heap after encode), and the repo's scratch_scaling bench. None run here. Measured instead: about 60 extra instructions per tiny encode (about 3%); back-to-back 6 MB GPT-2 inputs cost about 10-15% more CPU time, 3 MB Llama-2 about 3%, both indicative.
14. **Correctness risks:** Ids must stay byte-exact. The starts, flags and later bitmaps must be freed together: only starts.len() is checked (pre_tokenizer.rs:148), and my first naive version panicked on the next encode. Four cache eviction tests depend on the wrong budget constant and need it corrected.
15. **Effort:** 2-4, including tokbench runs on a quiet machine
16. **Hardware:** Ordinary machine; tokbench runs need it quiet.
17. **Maintainer activity:** SBrandeis reviews and merges almost everything here. Seven relevant outside PRs (not a random sample): first response in 1-4 days for six, none after 6 days for #2895; three merged. No maintainer has commented on #2927.
18. **Related pull requests:** #2917 (merged, pool count bound), #2909 (outside draft closed in its favour), #2365, #2223 (ArthurZucker: "prevent the cache from adding very long sequences"), #2637 (input splitting, stale draft), #2889 (memory cost questioned), #2895 (open)
19. **Competing work** (skeptic's independent search): No direct competitor found. Two adjacent open PRs are not in the dossier. (1) https://github.com/huggingface/tokenizers/pull/2542 (nov3o, last push Dec 12, no maintainer reply to three pings) cuts one long input into about 1 MiB chunks. By its description it covers GPT-regex, Whitespace and Bert pre-tokenizers, not tokenizers without one such as Llama-2. If merged it would shrink scratches for split tokenizers. (2) https://github.com/huggingface/tokenizers/pull/2741 (zutotonno) bounds the BPE cache on the 0.23.x line only. Listings read: 25 most recently updated PRs; PR searches 'shrink', 'long input is:open', 'high-water OR peak memory OR memory usage', 'release scratch buffers'; authors eust-w (only #2909) and SBrandeis (21 open, none on this); 25 newest issues; memory issues; last 30 commits under tk-encode/src (newest are #2882 and #2917, Dec 21). Pushed branches were checked by name only. main is still b54f6462. #2927 has no comments, assignee or linked PR, and the reporter does not offer to contribute.
    Availability: **available**. No claim and no offer to contribute from the reporter. PR searches: "2927" (0), "retain buffer oversized" (0), "scratch pool" (13), memory/RSS/scratch (first 25 of 107), "word cache" (first 25 of 57), authors zhu-he (0), SBrandeis and McPatate, PRs since Dec 23. Nothing competing. High race risk: SBrandeis fixed #2908 himself in two days and closed outside draft #2909.
20. **Contribution instructions (first step):** Human posts a short comment on #2927 with the heap table and Llama-2 finding, asks whether SBrandeis is on it and whether a fixed per-buffer cap is acceptable, then opens a draft PR. CONTRIBUTING.md: "Using a model to help is fine. Opening a PR you have not read, do not understand, and cannot defend is not." No claim, CLA, DCO or disclosure rule found.
21. **AI policy class:** restricts_autonomous. See `contribution-policies.md`.
22. **GSoC relevance:** None direct: Hugging Face is not in the 2024, 2025 or 2026 GSoC organization lists (checked today). No 2027 thread was looked for.
23. **Weighted score:** 55 before penalties (production 7/18 + measurable 9/15 + technical 5/12 + maintainer 4/12 + reproducibility 10/10 + feasibility 9/10 + long-term 4/8 + gsoc 1/7 + portfolio 3/5 + reviewability 3/3); penalties -6; **net 49**.
    - -4: Unclear maintainer interest and high race risk: SBrandeis fixed the sister issue himself and closed an outside draft
    - -2: Unclear requirements: cap value, fixed or configurable, and whether the target is live heap or RSS
24. **Confidence:** high. Skeptic verdict: confirmed.
25. **Reasons against:** SBrandeis may fix it first. Retention is deliberate, and repeated multi-megabyte inputs get slower. The cap is a magic number while the issue suggests a configurable one. It adds instructions to a tiny-encode path he just tuned. He may prefer input splitting. The headline input is artificial, so lead with Llama-2 on English.

**Skeptic's corrections:** 
  - 1. Do not promise that RSS returns to baseline. Report live heap and RSS separately, and include the Llama-2 four-thread row (962 to about 135 MiB, warm 29) and the T5 'a' row (268 to 232, warm 43).
  - 2. Say the change addresses #2927 in part. Peak memory, the reporter's first request, is almost unchanged.
  - 3. Limit 'under 0.1 MiB kept' to one thread at multi-megabyte sizes; the prototype keeps about 2 MiB after a 128 KiB 'a' input.
  - 4. Add #2542 as adjacent open work that would reduce the problem for split tokenizers but not for Llama-2 style ones.
  - 5. Lower the total from 54 to 49 (subtotal 55, penalties -6), and re-check the issue just before commenting because the race risk is high. GSoC status was not re-checked. Notes: /home/user/Oss/oss-engineering/research/dossiers/tokenizers-2927.verify.md

**Lead's note:** Memory retention after one long input is a real production problem. High race risk and no ladder or GSoC route in this project.

Files: `dossiers/tokenizers-2927.md`, `dossiers/tokenizers-2927.verify.md`.

### 9. `to_thread` is slow: V2Codec makes a thread round trip per chunk even with no codec work (regression since 3.3.0)

1. **Repository:** zarr-developers/zarr-python
2. **Issue or source:** https://github.com/zarr-developers/zarr-python/issues/4293
3. **Status:** Open; no assignee, labels, milestone, linked PR or branch. Three comments; the last is Duo-ee, Oct 28, 2026, asking which direction is acceptable. No maintainer reply since. CPython closed the related issue #136084 as not planned on Dec 13, 2026.
4. **Last checked:** 2026-12-24T23:31Z (upstream commit `ad1d93df54541353049baa5f50619c04b0e4c9a5`)
5. **Problem:** Since 3.3.0 (#3885) every Zarr v2 chunk goes through `asyncio.to_thread`, even with no compressor and no filter. For small chunks the hop costs far more than the work.
6. **User impact:** Zarr v2 arrays without compressor or filters and with small chunks: a non-default setup whose prevalence is unverified. v3 uncompressed did not regress. Compressed arrays had the same single hop in 3.2.1. The effect is smaller on LocalStore, and remote latency should dominate elsewhere (inferred).
7. **Source files:** src/zarr/codecs/_v2.py:173,180; src/zarr/codecs/bytes.py; zstd.py:91,105; gzip.py:74,88; blosc.py:338,356; numcodecs/_codecs.py:218-292; src/zarr/core/codec_pipeline.py; src/zarr/core/config.py:121; tests/test_v2.py; tests/benchmarks/test_e2e.py
8. **Existing implementation:** `V2Codec._decode_single` and `_encode_single` always await `asyncio.to_thread(self._*_sync)`. In 3.2.1 only compressor and filter calls were sent to threads. v3 `BytesCodec` runs inline. Default `batch_size` is 1, so each chunk is its own batch.
9. **Root cause** (confidence: high): #3885 turned the V2Codec async methods into thin `to_thread` wrappers over the sync methods, without skipping the hop when there is no codec work (_v2.py:173,180 at ad1d93d).
10. **Evidence** (reproduced locally: yes): Codec hops per chunk, v2 uncompressed: 0 (3.2.1), 1 (3.3.0, 3.5.0), 0 (patched). Voluntary context switches writing 1,000 chunks: 3, 2027, 6. MemoryStore CPU, main vs patch: writes 1.3-1.5x, reads 1.6-1.9x; differences at 1 MB and up are within noise. Load average was 12-19 on 4 vCPU, so timings are indicative only.
11. **Proposed investigation:** Offer both variants as a choice; describe it as part of the issue, not a fix for it.
12. **Possible implementation:** A: V2Codec without codecs skips the thread (A1 always inline; A2 decode inline, encode inline below 1 MiB). B: run any small chunk inline; cutoff depends on codec and cores and is unresolved. C: one hop per group of chunks or change the default pipeline; tied to #4217.
    Recommended: A2. Always-inline restores 3.2.1 but stalls the shared event loop on large F-order writes: median 363 ms at 64 MiB versus 42 ms on main; the guard keeps it at 44 ms. Decode costs about 5 us at any size. Accept A1 if d-v-b prefers simplicity.
13. **Benchmark strategy:** Add a cheap v2, no-compressor, many-small-chunks case to tests/benchmarks: current e2e cases use v3 arrays with 100 KB or larger chunks and miss this. Report 3.2.1, main and patch at 4 KB, 64 KB and 1 MB on an idle machine. CodSpeed runs when a maintainer adds the `benchmark` label.
14. **Correctness risks:** Low: both paths call the same sync methods, so bytes, pickle check and decode limits are unchanged. Main risk is blocking the shared event loop on large copies. Prototype: 3,349 related tests passed; the final spelling passed a 447-test subset, ruff and mypy. Full suite not run; GPU buffers untested. A hop-count test is needed.
15. **Effort:** 1-2 for option A including tests, idle-machine numbers and write-up; option B 5-10 plus design discussion (inferred)
16. **Hardware:** Ordinary machine; idle for timings.
17. **Maintainer activity:** d-v-b reviewed and merged all seven sampled outside PRs. First response in days: 1, 3, 3, 5, 7, 17, 25 (median 5); merge after 3 to 26 days. Hand-picked sample of merged PRs, so optimistic. Open PRs #4719, #4728 and #4517 show no maintainer review after 15, 11 and 69 days.
18. **Related pull requests:** #3885 (cause, merged); #4194 (moved fused compute off the event loop, merged); #4719 (large scatter copies off the loop, 1 MiB cutoff, open); #4728 (fused worker count, open); #4113 (get_many in the default pipeline, open); #4517 (BytesCodec dtype checks, open)
19. **Competing work** (skeptic's independent search): 
  - No competing fix found. Fresh PR searches: 'uncompressed' (24), '_v2.py inline' (0), 'event loop' (51, only page 1 read), open 'small chunks' (7), open 'thread' (25), open label 'benchmark' (3), author vinayakgarg20 (1), all 40 open d-v-b PRs, all 4 open maxrjones PRs, Duo-ee (2), and the 25 most recently updated PRs. The _v2.py history shows only #3885, #4465 and the Dec 23 security merge.
  - Related items absent from the dossier, none competing: https://github.com/zarr-developers/zarr-python/issues/3720 (d-v-b's open chunk-encoding performance tracker), https://github.com/zarr-developers/zarr-python/issues/2904 (codec pipeline performance), draft https://github.com/zarr-developers/zarr-python/pull/4319 (zarr-codec package) and https://github.com/zarr-developers/zarr-python/pull/3332 (codec v2/v3 metadata). Their pages did not show whether #4319 or #3332 touch V2Codec. vinayakgarg20 (author of #4719) works in this area but does not mention #4293 on the pages read. Forks were not checked.
    Availability: **ask_first**. No claim or willingness statement. Duo-ee proposed both directions but did not offer a PR; their two PRs are unrelated. PR searches (4293, to_thread, V2Codec, asyncio thread codec, open codec pipeline, perf titles, plus lists for Duo-ee, maxrjones, d-v-b) found no fix; some multi-page lists were read only on page 1. `_v2.py` history shows no indirect fix.
20. **Contribution instructions (first step):** Human comments on #4293 in their own words with their own Linux numbers, proposes a direction, asks d-v-b about large chunks and asks Duo-ee whether they plan a PR. AI may help with code, tests and analysis the human fully reviews; AI-generated text may not be pasted into comments, PR descriptions or review replies. PR template requires a human attestation.
21. **AI policy class:** restricts_autonomous. See `contribution-policies.md`.
22. **GSoC relevance:** Weak. Zarr's GSoC README records participation in 2022, and a 2024 ideas list exists. The NumFOCUS 2026 list has 20 sub-organisations and Zarr is not among them. No 2027 page or thread was found.
23. **Weighted score:** 52 before penalties (production 5/18 + measurable 8/15 + technical 4/12 + maintainer 6/12 + reproducibility 9/10 + feasibility 9/10 + long-term 4/8 + gsoc 1/7 + portfolio 3/5 + reviewability 3/3); penalties -5; **net 47**.
    - -2: Unclear maintainer direction: the question of which fix is acceptable has been unanswered since Oct 28
    - -2: The sync/async redesign (#4217) and FusedCodecPipeline may make the code obsolete
    - -1: Duo-ee has prior interest and proposed the same minimal fix
24. **Confidence:** high. Skeptic verdict: confirmed.
25. **Reasons against:** Uncompressed v2 may be judged too niche; d-v-b may want one general answer for all codecs or point users to FusedCodecPipeline; work on the event loop runs against #4194 and #4532; the 1 MiB constant can look arbitrary; #4217 may replace this code; Duo-ee may submit first.

**Skeptic's corrections:** 
  - 1. Offer A1 and A2 as a choice and do not present A2 as clearly better: uncompressed v3 arrays with TransposeCodec already block the event loop for about 0.5 s at 64 MiB on 3.5.0, so A1 only matches v3 behaviour.
  - 2. Describe any V2Codec PR as "part of #4293", not "closes": the issue asks for a faster general alternative to to_thread.
  - 3. Add d-v-b's 3.3.0 blog statement on uncompressed chunks as the best alignment evidence, and note that its FusedCodecPipeline with max_workers=1 workaround is also a reason to decline.
  - 4. Lower the scores to a subtotal of 52, net 47 (dossier: 56, net 51). It remains a good small first PR and a weak flagship.
  - 5. The v3 transpose stall is possible separate follow-up work, best raised alongside #4719 and #4532.

**Lead's note:** Zarr forbids pasting AI-generated text into comments and pull request descriptions and requires a human attestation; the owner would have to write all of it.

Files: `dossiers/zarr-4293.md`, `dossiers/zarr-4293.verify.md`.

### 10. Nested NULLIF or BETWEEN over foldable operands takes exponential time to optimize

1. **Repository:** apache/spark
2. **Issue or source:** https://issues.apache.org/jira/browse/SPARK-62350
3. **Status:** Open, Major, SQL, affects 5.0.0. Unassigned, 0 comments, no linked PR, last updated 2026-11-25. Still reproduces on a master snapshot built 2026-12-24.
4. **Last checked:** 2026-12-24T23:53Z (upstream commit `bf3b5e11104dc61d8d2ff31cebf27f49ac834487 (source read); 63be6f82dd27ee48dd87b48c69d127020d68ab84 (master snapshot jars run; the six relevant files are identical)`)
5. **Problem:** Optimizer time is exponential in nesting depth when a constant expression is read more than once per level. This covers the ticket's nested NULLIF/BETWEEN and also, not in the ticket, chained withColumn/subquery CASE expressions over a constant column.
6. **User impact:** Default configuration; the driver stalls in planning for seconds and doubles per level. Needs a constant base and depth of roughly 10-20, so it is uncommon outside generated SQL. No user report found.
7. **Source files:** Under sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst: optimizer/Optimizer.scala (CollapseProject 1963, 2079, 2091, isCheap 2249), optimizer/RewriteWithExpression.scala (364-381, 416-453), optimizer/expressions.scala (ConstantFolding), expressions/With.scala.
8. **Existing implementation:** ResolveDefaultColumnsUtil.foldWiths (SPARK-60029, #60816) evaluates each definition once, but only for column defaults. ConstantFolding.constantFolding already supports swallowing failures without tagging nodes.
9. **Root cause** (confidence: high): The ticket blames RewriteWithExpression, but for SELECT that rule shrinks the plan (66 to 56 nodes). CollapseProject then expands it (56 to 1277), because isCheap treats any foldable tree as free to copy and ConstantFolding runs later. In conditional branches and commands, RewriteWithExpression.inlineDefs does copy directly.
10. **Evidence** (reproduced locally: yes): Peak plan nodes on master snapshot 63be6f82: 77, 317, 1277, 5117, 20477 at depths 4-12 (2^d); over a column, linear. CASE with 4 reads grows 4^d. pyspark 4.3.0: 608 ms at depth 18, 2282 ms at 20; withColumn chain 2639 ms at 12. Shared VM: times indicative, node counts deterministic. V2 DDL/DELETE timings not reproduced end to end.
11. **Proposed investigation:** Raise the column-operand DELETE/UPDATE case; run the golden-file, sql/core and plan-stability suites; plan a separate ticket for the constant-column scope.
12. **Possible implementation:** A: fold an all-foldable With in RewriteWithExpression (ticket's sketch; leaves constant-column chains exponential). B: evaluate a foldable producer once before copying it, in CollapseProject and inlineDefs. C: optimizer-wide size budget or DAG-aware substitution (earlier leaf-limit PRs #21993 and #29094 closed unmerged).
    Recommended: Option B. Prototype is linear on all tested literal/constant shapes (depth 12: 98-159 nodes), gives identical results on 13 check queries, and passes 379 tests in 13 Catalyst suites. Golden-file, sql/core and plan-stability suites were not run. Always-failing definitions and column operands in commands stay exponential.
13. **Benchmark strategy:** Lead with node-count assertions, as the merged sibling #58779 did, plus a before/after table of optimizer time by depth and a TPC-DS planning-time check for overhead. No optimizer benchmark exists; AnalyzerBenchmark is the nearest model. Generate any results file through the fork's GitHub Actions.
14. **Correctness risks:** Failing foldables in untaken branches must not fail planning under ANSI. Impure foldables such as aes_encrypt would be evaluated once instead of per copy. CommonExpressionDef must stay Unevaluable. Earlier folding may change golden plans or partitioning/ordering matching (SPARK-62263).
15. **Effort:** 6-9 days (inferred), plus 1-2 weeks of calendar time waiting on the reporter. Ordinary laptop plus fork CI.
16. **Hardware:** Ordinary laptop plus fork CI.
17. **Maintainer activity:** Active: LuciferYang, dongjoon-hyun, cloud-fan, uros-b, sarutak. Hand-picked sample of 6 recent PRs by apparent outsiders: first human review in 0, 0, 3 and 9 days, two with none after 15 days and 6 weeks. Three merged, three still open.
18. **Related pull requests:** #60816 and #61167 (column-default fix, merged), #58779 (analysis-time sibling, merged), #60869, #61359, #61370 (LuciferYang, open), #59655 (CollapseProject reference counting, open). SPARK-24983 was closed 2026-12-07 with an invitation to reopen given a reproducer.
19. **Competing work** (skeptic's independent search): 
  - No competing fix found, so ask_first is right. Jira re-read 2026-12-25 00:10 UTC: Open, unassigned, 0 comments, 0 links. Git log since 2026-10-15 on the four relevant files shows no fix.
  - PR searches run: open "foldable" (54 hits, page 1 only); "mergeProjectExpressions OR isCheap OR foldWiths" (34 hits, page 1 only); open "planning time" optimizer since October (16); LuciferYang's PRs after 2026-12-08 (6).
  - Adjacent work the dossier did not list, none of which fixes this:
  - https://github.com/apache/spark/pull/58882 (LuciferYang, draft, SPARK-59603; uses isCheap as a skip test).
  - https://issues.apache.org/jira/browse/SPARK-63083 (LuciferYang, 2026-12-18; inlining cheap definitions in conditional branches, same rule).
  - https://github.com/apache/spark/pull/61794 (cloud-fan, 2026-12-24; DelegateExpression, converts no existing expression yet).
  - #60869 is still open and active, with a sarutak review on Dec 11 and a later commit.
    Availability: **ask_first**. No PR found by issue number, RewriteWithExpression, exponential, NULLIF foldable, CollapseProject and FoldablePropagation searches (some only page 1), or LuciferYang's recent PRs. The reporter, an active committer, stated no intention. His open #60869 rewrites the same canSubstitute condition.
20. **Contribution instructions (first step):** Human comments on SPARK-62350 with the per-rule node counts and the no-NULLIF reproducer, and asks Yang Jie if he plans to take it and which scope he prefers. No assignment needed ("There is no need to be the Assignee"). AI may help draft; the PR must state "Generated-by: <tool> <version>". Human posts and pushes.
21. **AI policy class:** disclosure_required. See `contribution-policies.md`.
22. **GSoC relevance:** Weak. Only one Spark idea found for 2026 (SPARK-55163), still open and described in July 2026 comments as blocked by a -1 binding vote. No 2027 thread found.
23. **Weighted score:** 54 before penalties (production 5/18 + measurable 8/15 + technical 7/12 + maintainer 6/12 + reproducibility 10/10 + feasibility 8/10 + long-term 4/8 + gsoc 1/7 + portfolio 3/5 + reviewability 2/3); penalties -8; **net 46**.
    - -4: Overlapping open PR #60869 rewrites the same condition, and the reporter is an active committer who may take the ticket himself
    - -4: Unclear maintainer interest: the broader CollapseProject scope is not agreed, no user report exists, and the reporter deferred the sibling growth in commands 'until the nesting shows up in practice'
24. **Confidence:** high. Skeptic verdict: weakened.
25. **Reasons against:** Rare query shape with no user report; the reporter may do it himself or fold it into #60869; reviewers may resist extra evaluation in CollapseProject, which runs on every query; golden-plan churn; partial fix; the broader scope may need its own JIRA.

**Skeptic's corrections:** 
  - 1. Lower demand and the total: 54 minus 8 = 46, against the dossier's 55. Cite the #59217 exchange, where the reporter chose to leave the same 2^k growth in commands until nesting shows up in practice.
  - 2. State that the CollapseProject-only PR fixes the SELECT and subquery forms but not NULLIF in a CASE branch. Closing the ticket also needs the inlineDefs change, which collides with #60869.
  - 3. Raise the column-operand DELETE/UPDATE case in the first Jira comment. It is the more realistic query, its final plan stays exponential end to end, and option B does not address it.
  - 4. Do not present SPARK-24983 as an invitation that our reproducer satisfies, and correct the #58779 precedent (3^n to 2^n under explicit inlining only).
  - 5. Plan a separate JIRA for the constant-column scope, and be ready to explain why the simpler literal-only isCheap change is worse.

**Lead's note:** Exponential optimiser time is a strong finding, but an open pull request rewrites the same condition and the reporter may take it.

Files: `dossiers/spark-62350.md`, `dossiers/spark-62350.verify.md`.

## Other qualified opportunities

Deeply evaluated, reproduced locally, and ranked below the top 10.

| Rank | Opportunity | Repository | Net score | Availability | Verdict | Main reason it ranks lower |
|---|---|---|---|---|---|---|
| 11 | [Parquet dictionary page decode copies and validates the whole dictionary (#11303); large distinct binaries ~2x slower than parquet-cpp (#10694)](https://github.com/apache/arrow-rs/issues/11303) | apache/arrow-rs | 43 (55 -12) | ask_first | weakened | Another contributor stated interest on #11303, which covers both options; the simple option slows small-value BINARY scans by about 15% as prototyped; with the same allocator arrow-rs is already faster than parquet-cpp. |
| 12 | [Avoid duplicate FileActionKey allocations in incremental scans (sibling #3233: Box<str> keys)](https://github.com/delta-io/delta-kernel-rs/issues/3235) | delta-io/delta-kernel-rs | 39 (46 -7) | ask_first | weakened | No maintainer reply; open bug #4683 may change how pruned Adds are tracked in the same visitor; no reliable peak-memory gain on multi-commit ranges. |
| 13 | [Decrease Provider API usage by 10-50x (core part: fixed 5 s termination polling)](https://github.com/kubernetes-sigs/karpenter/issues/3744) | kubernetes-sigs/karpenter | 37 (45 -8) | ask_first | weakened | The recommended core change saves about 6% of AWS calls in the simulation and slows node cleanup; the larger saving is in the AWS provider and is unverified on real EC2. |
| 14 | [Quadratic newline scan in the Task SDK supervisor socket reader (with siblings #71721 and #69814 assessed)](https://github.com/apache/airflow/issues/66158) | apache/airflow | 34 (41 -7) | ask_first | weakened | Real and unfixed but niche; the reported symptom is owned by open pull request #79253. Siblings #71721 and #69814 score higher (about 48 each, rough) and need their own check. |
| 15 | [Pipelined writer: lock-free coalescing and non-blocking fan-out sends](https://github.com/apache/datafusion-ballista/issues/2674) | apache/datafusion-ballista | 32 (39 -7) | available | weakened | The claimed slowdown was not reproduced: the model shows about 1% or less lost to the lock for uniform keys. At most a benchmark-first pull request with a null result expected. |
| 16 | [[core] make autoscaler scalable (autoscaler v1 get_nodes_for is quadratic in pending demand)](https://github.com/ray-project/ray/issues/63812) | ray-project/ray | 29 (39 -10) | ask_first | weakened | The maintainer discourages investment in autoscaler v1 and the reporter already published a full patch. A separate v2 finding (deep copy per pending placement group) needs its own evaluation and overlaps open pull request #68679. |
| 17 | [Avoid processing retained payloads of null values in Base64 kernels](https://github.com/apache/arrow-rs/issues/11082) | apache/arrow-rs | 27 (36 -9) | ask_first | weakened | The minify kernel merged on 2026-12-23 removes nearly all of the measured cost when called first; the reporter has an outstanding offer to open the pull request. |

### Further findings from the arrow-rs profiling hunt

Unreported problems found by reading and measuring arrow-rs at `7b3817582400` (full report: `raw/C-arrow-rs-hunt.md`). They were reproduced once and have not been through a second independent check, so they carry no score yet. The first finding is the selected contribution above.

| # | Finding | Where | Confidence | Why it is not first |
|---|---|---|---|---|
| H2 | concat of ListView copies every input's full child values, and the output keeps the bloat | arrow-select/src/concat.rs concat_list_view (line 326), concat of unsliced values at line 355, global_offset at line 373 | high | Overlapping views must stay shared and zero-size rows can have arbitrary offsets. Ask on an issue first because of adjacent ongoing work. |
| H3 | Extending a run-end encoded array through MutableArrayData is quadratic | arrow-data/src/transform/run.rs build_extend_arrays, loop at line 88 | medium | Low. Must keep the slice-offset handling from #11546. Only noticeable on large batches (1.7 ms at 8192 rows). |
| H4 | RowConverter encodes the full children of a sliced dense union | arrow-row/src/lib.rs lines 903-913, Codec::Union | medium | Adds one pass over type ids. Small audience, so better as a side issue than a first PR. |
| H5 | Scalar LIKE and comparison kernels evaluate the whole dictionary for each small batch | arrow-string/src/like.rs op_scalar (line 471); arrow-ord/src/cmp.rs apply | medium | Evaluating each value once is a deliberate and good design for ordinary dictionaries, so this is a heuristic trade-off that may be declined. Rich-T-kid is active in this area. |
| H6 | LargeUtf8 to BinaryView cast copies all string bytes; FixedSizeBinary casts copy value by value | arrow-cast/src/cast/mod.rs line 1446; arrow-cast/src/cast/binary.rs lines 57 and 92 | low | Zero-copy keeps the source buffer alive, as the sibling casts already do. Modest value, so weak on its own given the maintainers' review load. |

Two more findings surfaced inside dossiers and are **not scored** because they have not had their own availability check or skeptic pass:

- **Ray autoscaler v2 deep-copies every node per pending placement group** (found while evaluating ray-63812). 200 groups on 4,000 full nodes took 28.2 s; a shallow-list experiment took 1.6 s with equal launch counts and 622 tests passing (indicative timings). Open pull request #68679 changes the same gang-scheduling loop, and no real user report was found. See `dossiers/ray-63812.md` and its `.verify.md`.
- **Airflow siblings #71721 (masking key cache) and #69814** (found while evaluating airflow-66158). The skeptic's rough net score is about 48 each. #71721's patch in #75232 needs rework after #73797; #69814's benefit still needs reproducing. See `dossiers/airflow-66158.verify.md`.

## The six initial leads

All six were re-validated against upstream on 2026-12-24. None is a suitable primary target.

| Lead | Present at upstream HEAD | Who is working on it | Verdict |
|---|---|---|---|
| [datafusion #26937](https://github.com/apache/datafusion/issues/26937) GenericDistinctBuffer::size under-reports memory | Yes | Issue author has open PR #26941 | Complementary only |
| [datafusion #20942](https://github.com/apache/datafusion/issues/20942) MultiDistinctToCrossJoin | Yes | A PMC member's complete PR #20940 lapsed on 2026-05-29; direction mixed | Complementary only |
| [datafusion #23978](https://github.com/apache/datafusion/issues/23978) page-index load bypasses FileMetadataCache | Yes | Open PR #27488, approved by one committer, design issue #28560 | Complementary only |
| [ray #67565](https://github.com/ray-project/ray/issues/67565) Parquet statistics pruning | No: fixed by merged PR #68916 | Follow-up #69388 is owned | Reject |
| [ray #66999](https://github.com/ray-project/ray/issues/66999) ORC stripe split | Yes | Issue author's draft PR #67278 | Complementary only |
| [ray #66995](https://github.com/ray-project/ray/issues/66995) ORC statistics pruning | Yes | Issue author's draft PRs #67274 and #67278 | Complementary only |

Details: `raw/L-*.md` and `competing-work.md`.

## Excluded

- **Apache DataFusion, for agent-prepared work.** Its AI policy says it does "not accept contributions from fully autonomous agents" and tells an agent working without "meaningful, task-specific human supervision" to stop and to "exclude this repository from future autonomous contribution attempts". The three DataFusion leads are therefore research only. DataFusion remains part of the recommended ecosystem for work the owner personally directs and supervises task by task. In this investigation DataFusion was only read and built locally to measure downstream impact of the arrow-rs problem; nothing was prepared for it.
- **DuckDB.** Its policy prohibits AI-generated contributions.
- **Anything needing a GPU or paid infrastructure** (vLLM, SGLang, llama.cpp GPU paths, large-cluster benchmarks): not measurable here, and no charges were authorised.
- **Issues owned by someone else**: the six initial leads above; arrow-rs IPC writer problems for sliced ListView and dense unions (owned by a maintainer, #12182/#12185 and #12183/#12186).
- **Projects with no realistic path to maintainer status for an unaffiliated contributor** are not excluded from one-off fixes but are excluded as the primary ecosystem: Ray, Hugging Face libraries, Karpenter (see `raw/B-governance.md`).

## What would change this ranking

- The owner's answers on GSoC eligibility (student status, existing public contributions, earlier GSoC participation). If the owner is not a student and already has many merged pull requests, GSoC may not be open to them and the plan becomes a pure committer-path plan.
- A maintainer taking or fixing any item first. Fresh performance issues in these projects are often claimed within hours.
- Apache DataFusion or Arrow publishing (or not publishing) GSoC 2027 ideas under the ASF umbrella; the DataFusion thread was undecided when read.
- The owner choosing to supervise a specific DataFusion task personally, which would make DataFusion items eligible.
- Benchmark results on a quiet machine contradicting the indicative timings from the research waves.
