# Contribution log

The single record of what has and has not been done. Update a row on the day its status changes. Every CV line, profile text or application answer takes its status word from here.

**State on 2026-12-25 (UTC): nothing is public. No issue, comment, pull request, review or vote has been posted. Merged contributions: 0.**

Links in the tables below that point to an upstream issue point to **other people's** issues. They show the topic, not our work.

## 1. Active work

| Project | Item | Link | Type | Status | Date | Evidence file | AI assistance disclosed |
|---|---|---|---|---|---|---|---|
| apache/arrow-rs | `sort_to_indices` ranks the whole child array for every sliced List / ListView array | none (no public item; no existing report found) | pull request (planned) | Root cause identified | 2026-12-25 | [profiling report, finding 1](../research/raw/C-arrow-rs-hunt.md), [raw results](../investigations/arrow-rs-hunt/results/sort.md), [design](../investigations/arrow-rs-sort-sliced/DESIGN.md), [experiment results](../investigations/arrow-rs-sort-sliced/downstream/slices-results.md), [search for existing reports](../investigations/arrow-rs-sort-sliced/landscape/REPORT.md) | not applicable |
| apache/calcite | Top-down planning of a 4-table join is slow with the merge join rule | [CALCITE-7903](https://issues.apache.org/jira/browse/CALCITE-7903) | pull request (planned) | Root cause identified | 2026-12-25 | [dossier](../research/dossiers/calcite-7903.md), [check](../research/dossiers/calcite-7903.verify.md), [scripts and prototypes](../investigations/calcite-7903/) | not applicable |

**Why the arrow-rs row says "Root cause identified" and no more.** Checked 2026-12-25, about 01:09 UTC, while that work was still running:

- Shown: the cost grows with the number of slices, in both the List and ListView cases (`sort.md`, measured at the earlier commit `7b381758`). The mechanism is named in the source, and a design is chosen (`DESIGN.md`).
- Confirmed by an experiment: a copy of `arrow-ord` 60.2.0 with a switch for the chosen design. For 32 slices of 8,192 rows, bytes requested fall from 1,350,674,464 to 50,070,568 for List and from 1,350,952,960 to 50,349,064 for ListView (`slices-results.md`). The copy's own notes call the switch measurement scaffolding, not for upstream.
- Not in the folder yet: results at the pinned commit `11f2fdb6`. Apart from the experiment code, the copied `sort.rs` is identical to the file at that commit.
- Not found: a patch to arrow-rs. The "fixed" figures in the profiling report come from compacting the data outside the kernel. They are not a patch result.
- Seen outside the folder: an uncommitted edit to `sort_kernel.rs`, the benchmark file, in the local worktree `/home/user/upstream/arrow-rs-wt/bench`.
- Raise the status only when the matching evidence in section 5 exists.

**Why the Calcite row is not "Prototype ready".** Two prototype patches exist and each confirmed one cause, but their own notes call them throw-away and not for submission. The independent check adds two limits: the slowdown needs two options that are off by default, and version 1.43.0 is about to be frozen (its release manager proposed 2026-12-26), so no planner pull request should be opened until it is out.

## 2. Follow-ups found in arrow-rs

All were measured on 2026-12-24. None has been started. No existing report was found for any of them, but searches read only the first page of long result lists, so repeat them before filing anything.

| Project | Item | Link | Type | Status | Date | Evidence file | AI assistance disclosed |
|---|---|---|---|---|---|---|---|
| apache/arrow-rs | Same sort problem for Dictionary arrays | none | none yet | Reproduced | 2026-12-24 | [report, finding 1](../research/raw/C-arrow-rs-hunt.md) | not applicable |
| apache/arrow-rs | `concat` of ListView copies each input's full child | none | none yet | Reproduced | 2026-12-24 | [report, finding 2](../research/raw/C-arrow-rs-hunt.md) | not applicable |
| apache/arrow-rs | Quadratic extend for run-end encoded arrays | none | none yet | Reproduced | 2026-12-24 | [report, finding 3](../research/raw/C-arrow-rs-hunt.md) | not applicable |
| apache/arrow-rs | `RowConverter` encodes full dense-union children per slice | none | none yet | Reproduced | 2026-12-24 | [report, finding 4](../research/raw/C-arrow-rs-hunt.md) | not applicable |

Findings 5 and 6 of the same report were also measured. The report rates them as a design trade-off and as low impact. They have no row because no work is planned.

## 3. Evaluated, not selected

These rows are research. They are **not contributions** and must not be counted as such. The date is the day of the independent check.

| Project | Item | Link | Type | Status | Date | Evidence file | AI assistance disclosed |
|---|---|---|---|---|---|---|---|
| apache/arrow-rs (parquet) | Dictionary page decode copies and validates the whole dictionary | [#11303](https://github.com/apache/arrow-rs/issues/11303), [#10694](https://github.com/apache/arrow-rs/issues/10694) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/arrow-rs-parquet-dict.md), [check](../research/dossiers/arrow-rs-parquet-dict.verify.md), [scripts](../investigations/arrow-rs-parquet-dict/) | not applicable |
| apache/arrow-rs | Base64 kernels process payloads hidden under nulls | [#11082](https://github.com/apache/arrow-rs/issues/11082) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/arrow-rs-base64.md), [check](../research/dossiers/arrow-rs-base64.verify.md), [scripts](../investigations/arrow-rs-base64/) | not applicable |
| apache/airflow | Quadratic newline scan in the supervisor socket reader | [#66158](https://github.com/apache/airflow/issues/66158) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/airflow-66158.md), [check](../research/dossiers/airflow-66158.verify.md), [scripts](../investigations/airflow-66158/) | not applicable |
| dagster-io/dagster | Cron freshness policy re-validated on every load | [#34675](https://github.com/dagster-io/dagster/issues/34675) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/dagster-34675.md), [check](../research/dossiers/dagster-34675.verify.md), [scripts](../investigations/dagster-34675/) | not applicable |
| huggingface/datasets | Fast path for nested lists in NumPy, JAX and TF formatters | follow-up idea to [PR #9386](https://github.com/huggingface/datasets/pull/9386), which is someone else's merged work | none yet | Reproduced | 2026-12-24 | [dossier](../research/dossiers/hf-datasets-formatters.md), [check](../research/dossiers/hf-datasets-formatters.verify.md), [scripts](../investigations/hf-datasets-formatters/) | not applicable |
| huggingface/tokenizers | Memory stays high after encoding one long string | [#2927](https://github.com/huggingface/tokenizers/issues/2927) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/tokenizers-2927.md), [check](../research/dossiers/tokenizers-2927.verify.md), [scripts](../investigations/tokenizers-2927/) | not applicable |
| pola-rs/polars | Slow pickling of large LazyFrames | [#25707](https://github.com/pola-rs/polars/issues/25707) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/polars-25707.md), [check](../research/dossiers/polars-25707.verify.md), [scripts](../investigations/polars-25707/) | not applicable |
| zarr-developers/zarr-python | Thread round trip per chunk with no codec work | [#4293](https://github.com/zarr-developers/zarr-python/issues/4293) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/zarr-4293.md), [check](../research/dossiers/zarr-4293.verify.md), [scripts](../investigations/zarr-4293/) | not applicable |
| apache/pinot | Skip null rows inside scan filters | [#20465](https://github.com/apache/pinot/issues/20465) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/pinot-20465.md), [check](../research/dossiers/pinot-20465.verify.md), [scripts](../investigations/pinot-20465/) | not applicable |
| apache/spark | Nested NULLIF / BETWEEN: exponential optimiser time | [SPARK-62350](https://issues.apache.org/jira/browse/SPARK-62350) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/spark-62350.md), [check](../research/dossiers/spark-62350.verify.md), [scripts](../investigations/spark-62350/) | not applicable |
| apache/datafusion-ballista | Pipelined shuffle writer: locking and fan-out | [#2674](https://github.com/apache/datafusion-ballista/issues/2674) | none yet | Research only | 2026-12-25 | [dossier](../research/dossiers/ballista-2674.md), [check](../research/dossiers/ballista-2674.verify.md), [scripts](../investigations/ballista-2674/) | not applicable |
| ray-project/ray | Autoscaler v1 quadratic in pending demand | [#63812](https://github.com/ray-project/ray/issues/63812) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/ray-63812.md), [check](../research/dossiers/ray-63812.verify.md), [scripts](../investigations/ray-63812/) | not applicable |
| delta-io/delta-kernel-rs | Duplicate key allocations in incremental scans | [#3235](https://github.com/delta-io/delta-kernel-rs/issues/3235) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/delta-kernel-3235.md), [check](../research/dossiers/delta-kernel-3235.verify.md), [scripts](../investigations/delta-kernel-3235/) | not applicable |
| kubernetes-sigs/karpenter | Fixed 5 s termination polling | [#3744](https://github.com/kubernetes-sigs/karpenter/issues/3744) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/karpenter-3744.md), [check](../research/dossiers/karpenter-3744.verify.md), [scripts](../investigations/karpenter-3744/) | not applicable |
| vortex-data/vortex | Dictionary-shaped takes decode every row | [#12071](https://github.com/vortex-data/vortex/issues/12071) | none yet | Reproduced | 2026-12-25 | [dossier](../research/dossiers/vortex-12071.md), [check](../research/dossiers/vortex-12071.verify.md), [scripts](../investigations/vortex-12071/) | not applicable |

Notes on these rows:

- "Reproduced" means the behaviour was shown locally. Several folders also hold private prototypes. The rows stay at "Reproduced" because none of these items is being taken further.
- Ballista is "Research only": only a stand-alone model was run. Ballista itself was not built, and no slowdown was reproduced.
- Pinot and Polars were reproduced on released packages, not on the current main branch. The AWS part of the Karpenter result is a simulation.
- The independent check corrected several dossiers. Read the "check" file before quoting any number.
- Apache DataFusion has no row. It stays research-only until the owner personally picks one specific task and directs the work on it ([DECISIONS.md](../DECISIONS.md), D5). Add a row when that happens.

## 4. Public count for GSoC eligibility

GSoC contributors must be a student or an open source beginner. The FAQ still counts someone as a beginner if their experience only includes things such as "Opening a small number (<10) of issues or pull requests against various open source packages" or "Continued involvement in an open source project that you joined as part of GSoC preparation". It adds: "Regular contributors to an open source project are not beginners" ([FAQ](https://developers.google.com/open-source/gsoc/faq)). Whether the owner is a student is unknown; ask them. If not, the beginner test is the only route. Keep the count here.

| Source | Issues opened | Pull requests opened | How to find out |
|---|---|---|---|
| From this workspace, up to 2026-12-25 | 0 | 0 | this log |
| Owner's earlier public work | unknown | unknown | GitHub searches `is:issue author:<login>` and `is:pr author:<login>`, plus accounts on Jira and GitLab |
| Reviews and comments | 0 from here; earlier unknown | - | the FAQ does not say whether these count; ask gsoc-support@google.com if it matters |

If the owner proposes a GSoC project they already work on, the 2027 rules require the proposal to say so, and work done before acceptance does not count for evaluations ([rules summary](../research/raw/G-program-2027.md), section 2.4). The dates in this log are the record for that.

## 5. Status words

Use only these words, exactly as written. A row moves up only when the evidence in the second column exists.

| Status | Evidence needed |
|---|---|
| Research only | Sources read; the problem has not been shown in the real project |
| Reproduced | Script and stored output that show the problem at a named commit or version |
| Root cause identified | Cause located in the source, and confirmed by an experiment that removes it |
| Prototype ready | A patch that applies to a pinned commit and is meant to become the real change |
| Tests passing | New tests for the change and the project's own relevant tests pass; output stored |
| Benchmarks complete | Before and after numbers with commands, machine and inputs that get slower |
| Ready for owner review | Patch, tests, benchmarks and draft text are together in one place |
| Awaiting owner approval | The owner has read every line and can explain it; only the decision to post is open |
| Submitted | A public link exists. The owner posted it |
| In review | A person from the project has responded |
| Changes requested | A reviewer asked for changes |
| Merged | The project shows it as merged, or the commit is on the project's main branch |
| Closed | Finished without a merge, or, for a review, vote or report, finished. Say which in the item text |

Notes:

- The evidence column is this workspace's own rule, not an upstream one.
- Some projects show merged pull requests as "Closed" on GitHub; Apache Spark does ([community analysis](../research/community-analysis.md)). Then link the commit.
- For a review, a release verification or a benchmark report, use Submitted, In review and Closed only. They are never "Merged".

## 6. How to fill the last column

AI agents did the research, profiling and prototypes in every row above. "Not applicable" means only that no public text exists yet in which to disclose it.

From the status Submitted onward the value must be:

- **yes**: the public item says that AI was used and for what.
- **no**: allowed only if no AI was used, or if the project does not ask for it. Write the reason in the item text.

Rules differ, so check the project's current rule on the day of posting ([contribution policies](../research/contribution-policies.md)):

| Project | Rule in short |
|---|---|
| apache/arrow-rs | Fill in the "AI usage disclosure" section of the pull request template. "Be upfront about AI usage and summarise what was AI-generated" ([CONTRIBUTING.md](https://github.com/apache/arrow-rs/blob/main/CONTRIBUTING.md)) |
| apache/calcite | No rule of its own found. ASF guidance recommends naming the tool in the commit message ([ASF](https://www.apache.org/legal/generative-tooling.html)). Say it in the pull request text too |
| apache/pinot, apache/airflow, kubernetes-sigs/karpenter | No AI tool as commit co-author. For Airflow and Karpenter, disclose in the pull request text. For Pinot, do so as this workspace's own rule |

## 7. Blank rows to copy

Fill in only after the event has happened.

| Project | Item | Link | Type | Status | Date | Evidence file | AI assistance disclosed |
|---|---|---|---|---|---|---|---|
| \<project> | \<what it changes, one line> | \<pull request URL> | pull request | Submitted | \<YYYY-MM-DD> | \<file> | \<yes / no and why> |
| \<project> | Review of \<whose> pull request: \<what the review found> | \<link to the review comment> | review | Submitted | \<YYYY-MM-DD> | \<notes file> | \<yes / no and why> |
| \<project> | Verified release candidate \<version>, non-binding vote | \<mailing list permalink> | release verification | Submitted | \<YYYY-MM-DD> | \<output file> | \<yes / no and why> |
| \<project> | Benchmark of \<change> on \<machine> | \<link to the comment> | benchmark report | Submitted | \<YYYY-MM-DD> | \<raw results> | \<yes / no and why> |

Checked on 2026-12-25 against the workspace sources.
