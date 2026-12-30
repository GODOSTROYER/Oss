# Contribution log

**[Engineering record for all 24 ranks](../review-queue/HANDOFF.md)** · **20** ready for owner review, **4** ready as feedback on existing PRs.

The single record of what has and has not been done. Update a row on the day its status changes. Every CV line, profile text or application answer takes its status word from here.

**State on 2026-12-30 UTC.** No upstream issue, comment, pull request, review, vote or merge is recorded for this workspace. GitHub lists the research repository as public. This log does not establish the owner's activity outside the workspace.

Links in the tables below that point to an upstream issue point to **other people's** issues. They show the topic, not our work.

## Owner review record

Updated 30 December 2026. **20** ready for owner review, **4** ready as feedback on existing PRs. These are AI-assisted local proposals.
The [selected patch list](../review-queue/SELECTED.md) links the changes for each source commit. The [full queue](../review-queue/HANDOFF.md) identifies which patches
are ready to review and which overlap other contributors' work. Evidence reflects the linked version.

| Rank | Work | Stage | Evidence |
|---|---|---|---|
| 1 | [Arrow Rust · sort sliced List and LargeList arrays](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md) | Review | Both release builds matched 400,000 inputs. Sliced inputs were faster in all 50 pairs. Compact controls split 25/50, with a slowdown on the smallest List. |
| 2 | [Calcite · join planning](../review-queue/02-calcite/) | Review | Six native tests and 11 populated queries passed. All 13 estimates and 7,488 sort inputs per build matched expectations. Four-table expressions fell from 80,812 to 26,363. |
| 3 | [Datasets · streamed JAX weights and TensorFlow IDs](../review-queue/03-datasets/) | Feedback | Two public API regressions reproduced on PR 9426. The follow-up matched 676 checks across three backends. |
| 4 | [Polars · LazyFrame IPC chunk compatibility](../review-queue/04-polars/) | Feedback | All 63 reads matched across three writers and readers at the same schema fingerprint. PyArrow checked 2,958,755 rows. The PR wrote 77 chunks for a 20 MB IPC payload. |
| 5 | [Vortex · dictionary takes](../review-queue/05-vortex/) | Review | 6,887 library tests passed, one ignored. Both builds passed 14 release tests. In the matched sweep, all five patched ALP expansions ran faster in every pair. |
| 6 | [Dagster · avoid repeated cron freshness validation](../review-queue/06-dagster/) | Review | 354 tests passed, including 16 local gRPC cases. The bound matched 49,345 daily gaps. A 400-year calendar check matched all 18 recorded outcomes. |
| 7 | [Pinot · nullable scans](../review-queue/07-pinot/) | Review | 18 projects built and all 99 invocations passed. With a 1% index, reads fell from 235,721 to 2,353 for 1,180 rows. Another 4,092 nested scans matched per build. |
| 8 | [Tokenizers · word cache storage](../review-queue/08-tokenizers/) | Review | 295 library tests passed, or 296 with PR 2929. The cache released 25,165,808 more bytes after a 6 MiB spill was evicted. |
| 9 | [Zarr · cancellation in fused v2 reads and writes](../review-queue/09-zarr/) | Feedback | The two tests passed on main and failed on PR 4780. Adding two scheduling points gave 97 focused passes. The wider run passed 3,350 with 34 skips and two expected failures. |
| 10 | [Spark · nested SQL expressions](../review-queue/10-spark/) | Review | The Catalyst build passed 379 JUnit and 399 ScalaTest cases with one ignored. The overlays matched all 185 outcomes per comparison. Of 64 growth measurements, 29 fell and 35 held steady. |
| 11 | [Parquet · defer dictionary index allocation](../review-queue/11-parquet/) | Review | 2,440 Parquet tests passed and nine were ignored. All 18,430 decoder paths matched. Of 36 reader workloads, 24 requested fewer bytes and 12 held steady. |
| 12 | [Delta Kernel · incremental scan keys](../review-queue/12-delta/) | Review | 11,030 tests passed, 15 ignored. Median live bytes fell 5.2% to 49.9% across five workloads. Each workload made fewer allocation calls in all six pairs. |
| 13 | [Karpenter · reduce termination polling](../review-queue/13-karpenter/) | Review | On `1d3c5062` the full build, targeted vet, 123 Kubernetes specs and 13 interval cases passed. Earlier runs covered 60 simulations and a 29.998 s cleanup lag after restart. |
| 14 | [Airflow · copy the unfinished log line once](../review-queue/14-airflow-reader/) | Feedback | Main passed 22 tests and PR 80165 passed 23 after the fix. Each matched 22,500 traces. Slice lengths fell from 48,867,712 to 8,093,696 bytes on 20,000 short lines. |
| 15 | [Ballista · pipeline backpressure](../review-queue/15-ballista/) | Review | Two revisions passed 28 pipeline tests per variant and 400 queue observations combined. The newer revision passed 79 related tests. Two full queues still blocked both writers. |
| 16 | [Ray v1 · repeated demands](../review-queue/16-ray-demand/) | Review | 67 tests passed and 10,009 cases matched per seed. Across 18 local cluster comparisons, decisions matched. Fit checks fell from 258 to 46 on the full queue at cap 64. |
| 17 | [Arrow Rust · Base64 decode capacity](../review-queue/17-base64/) | Review | 850 tests passed on main and 498 with the adaptation for PR 12910. All four builds checked 790,240 arrays each. The 64-row case needed 194 bytes of capacity in place of 256. |
| 18 | [Arrow Rust · ListView concatenation](../review-queue/18-listview/) | Review | 652 tests passed. Nine workloads matched on x86-64 and 32-bit WASI. Joining 32 slices cut child length by 32× and ran faster in all 12 pairs. |
| 19 | [Arrow Rust · run-end extension](../review-queue/19-run-ends/) | Review | 115 tests passed. Both builds matched 648,960 requests on x86-64 and WASI. The 32-bit wide-tail failure was fixed. Six workloads were faster in all 12 pairs. |
| 20 | [Arrow Rust · dense unions](../review-queue/20-union/) | Review | 139 tests passed. Both builds matched 896 dictionary slices and 851,966 other encoded rows. Seven of 13 release inputs requested fewer bytes. Six, including the near-full case, matched. |
| 21 | [Arrow Rust · dictionary comparisons and LIKE](../review-queue/21-dictionary/) | Review | 838 tests passed and 551,282 row checks matched per build. In 12 pairs, 42 of 77 main workloads improved every time. All 24 ordered-search records matched the model. |
| 22 | [Arrow Rust · binary casts](../review-queue/22-casts/) | Review | All 856 tests passed on the current port. On the original pin, 13 IPC layouts had no growth. Short inline views ran faster in 32 of 36 pairs. |
| 23 | [Ray v2 · placement groups](../review-queue/23-ray-groups/) | Review | 633 tests passed. The scheduler matched in 18 local cluster comparisons. Deep copies fell from 30 to 22 on the full queue at cap 64. |
| 24 | [Airflow · serialized Dags and log field checks](../review-queue/24-airflow-cache/) | Review | With the reader, 427 tests passed and one was expected to fail. Eight regressions failed on unchanged sources. All 193 masked records arrived in order. |

## Earlier selection notes

The following rankings and selection decisions record the earlier research phase.
The table above gives the current state of the engineering work.

## 1. Active work

| Project | Item | Link | Type | Status | Date | Evidence file | AI assistance disclosed |
|---|---|---|---|---|---|---|---|
| apache/arrow-rs | Reduce child ranking on sliced Lists. Review List and LargeList first | no upstream item found | pull request (planned) | Ready for owner review | 2026-12-28 | [contribution report](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md), [List checks](../reviews/arrow-rs-sort-sliced/round2/list-only.md), [List measurements](../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md), [wider proposal and slower inputs](../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md) | drafted, no public submission |
| apache/calcite | Top-down planning of a 4-table join is slow with the merge join rule | [CALCITE-7903](https://issues.apache.org/jira/browse/CALCITE-7903) | pull request (planned) | Root cause identified | 2026-12-25 | [dossier](../research/dossiers/calcite-7903.md), [check](../research/dossiers/calcite-7903.verify.md), [scripts and prototypes](../investigations/calcite-7903/) | not applicable |

**Arrow Rust.** The [two alternatives](../implementation/arrow-rs-sort-sliced/) each consist of a benchmark and a fix. Both pairs apply at both checked revisions. The narrower one leaves ListView untouched. The [review](../reviews/arrow-rs-sort-sliced/round2/documents.md) covers the test evidence, timing variability, extra work on compact inputs and the separate mixed-row experiment. The owner still needs to review the patch, rerun it and decide whether to proceed. See decisions D10, D15, D16 and D20.

**Calcite.** Two experimental patches isolated the causes. The slowdown needs two
options that are off by default. On December 28 at 02:22 UTC,
[CALCITE-7903](https://issues.apache.org/jira/browse/CALCITE-7903) was open and
unassigned, with no comments or fix version. Its last update was October 29.
[Three commits](https://github.com/apache/calcite/compare/febe25f6ead891eb735466d10a4164e608762980...6ffa08497ae0deafa2b2689aa33df1df9f307a08)
had landed since the dossier. None touched the three files in the two experimental
patches. GitHub searches for the issue key found no matching pull request or
commit. These checks do not rule out work under another name.

The [build configuration](https://github.com/apache/calcite/blob/6ffa08497ae0deafa2b2689aa33df1df9f307a08/gradle.properties#L27-L29)
identified the 1.43.0 development version and the
[release history](https://github.com/apache/calcite/blob/6ffa08497ae0deafa2b2689aa33df1df9f307a08/site/_docs/history.md#L33-L36)
still lacked a release date. The proposed freeze alone does not establish a release.
Keep the December 25 results tied to `febe25f6`. Recheck ownership and release status
after Arrow enters review and before any contact.

## 2. Follow-ups found in arrow-rs

The initial profiling was on 2026-12-24. The dictionary experiment needs rework under decision D14. Recheck ownership and recent changes before selecting any follow-up.

| Project | Item | Link | Type | Status | Date | Evidence file | AI assistance disclosed |
|---|---|---|---|---|---|---|---|
| apache/arrow-rs | Ranking unused dictionary values | none | none yet | Root cause identified | 2026-12-25 | [experiment](../investigations/arrow-rs-sort-sliced/dict/), [review](../reviews/arrow-rs-sort-sliced/dict.md), [recheck](../reviews/arrow-rs-sort-sliced/verify-dict.md) | not applicable |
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

The following notes describe the earlier research checkpoint.

- At the December 25 checkpoint, Ballista had only a standalone model. Pinot and Polars used released packages. The later work on [Polars](../review-queue/04-polars/), [Pinot](../review-queue/07-pinot/) and [Ballista](../review-queue/15-ballista/) includes native builds and checks.
- The AWS portion of the Karpenter result is a simulation. The [Karpenter package](../review-queue/13-karpenter/) reports the scope of the Go build and tests.
- The independent check corrected several dossiers. Read the "check" file before quoting any number.
- Apache DataFusion has no row. It stays research-only until the owner personally picks one specific task and directs the work on it ([DECISIONS.md](../DECISIONS.md), D5). Add a row when that happens.

## 4. Public count for GSoC eligibility

GSoC contributors must be a student or an open source beginner. The FAQ still counts someone as a beginner if their experience only includes things such as "Opening a small number (<10) of issues or pull requests against various open source packages" or "Continued involvement in an open source project that you joined as part of GSoC preparation". It adds: "Regular contributors to an open source project are not beginners" ([FAQ](https://developers.google.com/open-source/gsoc/faq)). Whether the owner is a student is unknown; ask them. If not, the beginner test is the only route. Keep the count here.

| Source | Issues opened | Pull requests opened | How to find out |
|---|---|---|---|
| From this workspace, up to 2026-12-30 | 0 | 0 | this log |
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

AI agents helped with research, profiling and prototypes. "Not applicable" means no upstream text exists yet. The Arrow draft includes an AI usage disclosure.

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

Active work and submission counts updated 2026-12-30. Other research and policy summaries retain their original dates.
