# Contribution handoff

**30 December 2026 · [codex/finish-arrow-sort](https://github.com/GODOSTROYER/Oss/tree/codex/finish-arrow-sort)**

**20** ready for owner review, **4** ready as feedback on existing PRs. **Zero upstream submissions or merges** are recorded for this work.

The [inventory](../research/repository-inventory.md) covers 83 screenings of
81 repositories. The [ranking](../research/ranked-opportunities.md) records
46 leads and **24 qualified contributions**, including profiling discoveries.
Rank 24 selects log masking. Its [retained Dag tests](24-airflow-cache/model-refresh/review-76706/)
are feedback on an existing draft. See the [upstream references](UPSTREAM.md)
for overlap, credit and coordination.

Start with [the selected patches and source commits](SELECTED.md)
or [get all 24 folders in one ZIP](selected.zip). All 27
patches applied to the recorded versions of 54 files across 15 projects.
The [combined Arrow run](ARROW.md) passed 9,655 tests across eight contributions
in one workspace. An [Airflow comparison](24-airflow-cache/combined/) including
the earlier model patch passed 427 tests with one expected failure.

| Stage | Ranks | Count | Meaning |
|---|---|---:|---|
| Review | 1, 2, 5, 6, 7, 8, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24 | 20 | The owner can review the selected patch, tests and measured tradeoffs. |
| Feedback | 3, 4, 9, 14 | 4 | Review the evidence and proposed tests with the author of the linked PR. The original alternative stays archived. |

## All 24 contributions

Open a contribution to see its exact revision, patch, test results, replay instructions
and limitations. Smaller is better for operation counts. Timings are workload-specific.

| Rank | Contribution | Stage | Evidence | Decision or next check |
|---|---|---|---|---|
| 1 | [Arrow Rust · sort sliced List and LargeList arrays](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md) | Review | Both release builds matched 400,000 inputs. Sliced inputs were faster in all 50 pairs. Compact controls split 25/50, with a slowdown on the smallest List. | Review the [current limits and timing controls](arrow-current/). Keep ListView separate. |
| 2 | [Calcite · join planning](02-calcite/) | Review | Six native tests and 11 populated queries passed. All 13 estimates and 7,488 sort inputs per build matched expectations. Four-table expressions fell from 80,812 to 26,363. | Review [ordering and distribution](02-calcite/traits/). Keep limit-rule selection separate. |
| 3 | [Datasets · streamed JAX weights and TensorFlow IDs](03-datasets/) | Feedback | Two public API regressions reproduced on PR 9426. The follow-up matched 676 checks across three backends. | Review [the tests and follow-up](03-datasets/review-9426/) with the author. PR 9416 matched the 199 NumPy checks. |
| 4 | [Polars · LazyFrame IPC chunk compatibility](04-polars/) | Feedback | All 63 plan reads matched. PyArrow checked 2,958,755 rows. The main and PR builds with the test each passed 64 cases and ignored one. | Review [the compatibility test](04-polars/review-31832/) against PR 31832. Polars requires human verification and authorship of upstream messages. |
| 5 | [Vortex · dictionary takes](05-vortex/) | Review | 6,887 library tests passed, one ignored. Both builds passed 14 release tests. In the matched sweep, all five patched ALP expansions ran faster in every pair. | Check the allocation cost on near-equal sizes. Revisit the Widen assertion and FoR kernel if [11901](https://github.com/vortex-data/vortex/pull/11901) or [11906](https://github.com/vortex-data/vortex/pull/11906) lands. |
| 6 | [Dagster · avoid repeated cron freshness validation](06-dagster/) | Review | 354 tests passed, including 16 local gRPC cases. The bound matched 49,345 daily gaps. A 400-year calendar check matched all 18 recorded outcomes. | Review [the six calendars](06-dagster/current/) and conservative bounds. [PR 33952](06-dagster/current/cron33952/) would replace the parser. |
| 7 | [Pinot · nullable scans](07-pinot/) | Review | 18 projects built and all 99 invocations passed. With a 1% index, reads fell from 235,721 to 2,353 for 1,180 rows. Another 4,092 nested scans matched per build. | Review the [Maven and overlay runs](07-pinot/current/) and confirm the scope of part 2 with maintainers. |
| 8 | [Tokenizers · word cache storage](08-tokenizers/) | Review | 295 library tests passed, or 296 with PR 2929. The cache released 25,165,808 more bytes after a 6 MiB spill was evicted. | Review [the word cache change](08-tokenizers/word-cache/) and extra allocations on alternating spills. The original scratch buffer patch overlaps PR 2929. |
| 9 | [Zarr · cancellation in fused v2 reads and writes](09-zarr/) | Feedback | The two tests passed on main and failed on PR 4780. Adding two scheduling points gave 97 focused passes. The wider run passed 3,350 with 34 skips and two expected failures. | Review the [cancellation tests](09-zarr/review-4780/) with the author of [PR 4780](https://github.com/zarr-developers/zarr-python/pull/4780). |
| 10 | [Spark · nested SQL expressions](10-spark/) | Review | The Catalyst build passed 379 JUnit and 399 ScalaTest cases with one ignored on each of two revisions. All 185 outcomes matched per overlay comparison. Of 64 growth measurements, 29 fell and 35 held steady. | Review the [native build](10-spark/current/native.md) and the remaining growth in failing expressions and DELETE conditions. |
| 11 | [Parquet · defer dictionary index allocation](11-parquet/) | Review | 2,440 Parquet tests passed and nine were ignored. All 18,430 decoder paths matched. Of 36 reader workloads, 24 requested fewer bytes and 12 held steady. | Check [small pages and skip workloads](11-parquet/index/). [PR 12947](https://github.com/apache/arrow-rs/pull/12947) addresses value gathers separately. |
| 12 | [Delta Kernel · incremental scan keys](12-delta/) | Review | The selected build passed 11,035 tests with 15 ignored. Earlier heap tests used 5.2% to 49.9% fewer live bytes at the median across five workloads. | Review the [hashing tradeoff](12-delta/visitor/) and pruned re-adds in [issue 4683](https://github.com/delta-io/delta-kernel-rs/issues/4683). |
| 13 | [Karpenter · reduce termination polling](13-karpenter/) | Review | On `1d3c5062` the full build, targeted vet, 123 Kubernetes specs and 13 interval cases passed. Earlier runs covered 60 simulations and a 29.998 s cleanup lag after restart. | Review the [timing boundary](13-karpenter/restarts/) and acceptable delay. A polling cap cannot bound queue delays. |
| 14 | [Airflow · copy the unfinished log line once](14-airflow-reader/) | Feedback | Main passed 22 tests and PR 80165 passed 23 after the fix. Each matched 22,500 traces. Slice lengths fell from 48,867,712 to 8,093,696 bytes on 20,000 short lines. | Discuss the [copy change](14-airflow-reader/tail/) with the author of [PR 80165](https://github.com/apache/airflow/pull/80165), which already avoids rescanning. |
| 15 | [Ballista · pipeline backpressure](15-ballista/) | Review | Two revisions passed 28 pipeline tests per variant and 400 queue observations combined. The newer revision passed 79 related tests. Two full queues still blocked both writers. | Review the [probe](15-ballista/queue-progress/) separately. Coordinate the benchmark edits with [PR 2809](https://github.com/apache/datafusion-ballista/pull/2809). |
| 16 | [Ray v1 · repeated demands](16-ray-demand/) | Review | 67 tests passed and 10,009 cases matched per seed. Across 18 local cluster comparisons, decisions matched. Fit checks fell from 258 to 46 on the full queue at cap 64. | Credit the [issue author’s implementation](https://github.com/ray-project/ray/issues/63812) and confirm v1 interest. Review the [cluster run](16-ray-demand/cluster/) and mixed results on distinct requests. |
| 17 | [Arrow Rust · Base64 decode capacity](17-base64/) | Review | 850 tests passed on main and 498 with the adaptation for PR 12910. All four builds checked 790,240 arrays each. The 64-row case needed 194 bytes of capacity in place of 256. | Weigh [allocation and instruction costs](17-base64/engine/). The [existing PR](https://github.com/apache/arrow-rs/pull/12910) handles null payloads. |
| 18 | [Arrow Rust · ListView concatenation](18-listview/) | Review | 652 tests passed. Nine workloads matched on x86-64 and 32-bit WASI. Joining 32 slices cut child length by 32× and ran faster in all 12 pairs. | Weigh this against the compact and near-full cases, slower in 9 and 10 pairs respectively. |
| 19 | [Arrow Rust · run-end extension](19-run-ends/) | Review | 115 tests passed. Both builds matched 648,960 requests on x86-64 and WASI. The 32-bit wide-tail failure was fixed. Six workloads were faster in all 12 pairs. | Review the early repeated range, slower in 8 of 12 pairs. The 32-bit test used WASI. |
| 20 | [Arrow Rust · dense unions](20-union/) | Review | 139 tests passed. Both builds matched 896 dictionary slices and 851,966 other encoded rows. Seven of 13 release inputs requested fewer bytes. Six, including the near-full case, matched. | Review the cutoff and [draft-specific version](arrow-current/compat/). It passed 133 tests on [PR 12235](https://github.com/apache/arrow-rs/pull/12235). |
| 21 | [Arrow Rust · dictionary comparisons and LIKE](21-dictionary/) | Review | 838 tests passed and 551,282 row checks matched per build. In 12 pairs, 42 of 77 main workloads improved every time. All 24 ordered-search records matched the model. | Check the bitmap cost, distinct LIKE regressions and the nine-key cycle beyond the eight-result cache. |
| 22 | [Arrow Rust · binary casts](22-casts/) | Review | All 856 tests passed on the current port. On the original pin, 13 IPC layouts had no growth. Short inline views ran faster in 32 of 36 pairs. | Check the [selected port](22-casts/current/casts.diff), null-heavy regressions and [import change for PR 13012](arrow-current/compat/). |
| 23 | [Ray v2 · placement groups](23-ray-groups/) | Review | 633 tests passed. The scheduler matched in 18 local cluster comparisons. Deep copies fell from 30 to 22 on the full queue at cap 64. | Review [the cluster replay](16-ray-demand/cluster/) and recheck [PR 68679](https://github.com/ray-project/ray/pull/68679) on selector retries. |
| 24 | [Airflow · log field decisions](24-airflow-cache/) | Review | The six-field change passed 224 tests with one expected failure. All 118,000 decisions, redactions and merges matched. | Coordinate on [issue 71721](https://github.com/apache/airflow/issues/71721). Review [log fields](24-airflow-cache/log-refresh/) alone. Send no competing model patch for [draft 76706](24-airflow-cache/model-refresh/review-76706/). |

## Build and test coverage

All 24 ranks have executed tests. The scope differs by project.

- **17 compiled project or module builds** cover ranks 1, 2, 4, 5, 7, 8, 10, 11,
  12, 13, 15 and 17–22. Ranks 1, 11 and 17–22 also ran together in one
  Rust workspace. The other ranks use selected packages, suites or individual tests.
- **Three Python projects** ran pytest from source for ranks 3, 6 and 9.
- **Two Airflow contributions** at ranks 14 and 24 ran modified sources
  in installed environments.
- **Two Ray scheduler changes** at ranks 16 and 23 used project tests
  with a pinned binary distribution. Both also replayed demand captured from
  a local cluster across three worker caps.

Review status includes the measured tradeoffs and any known upstream
overlap. No rank is marked as having passed a project's full upstream CI.

## How to review

1. Choose a rank in [the patch list](SELECTED.md). Use [the export utility](pick.py) to check a local checkout and copy just the selected diffs to a new directory. Keep this repository available because some replay scripts use the earlier investigation harnesses.
2. Follow the instructions for the selected patch and source revision in the rank's review notes. Use the [original checkout steps](README.md#replay) only for the original experiment. Use a disposable checkout for each version.
3. Read the test scope, expected negative controls and measured regressions. Rerun in a fresh output directory. The included CPU, allocation and timing measures cannot predict production performance.
4. Review each changed line and check current issue ownership, competing work, project rules and credit. Keep the AI disclosure. This repository contains owner review materials. No upstream issues, comments or pull requests were created.

The earlier [paused checkpoint](https://github.com/GODOSTROYER/Oss/tree/9c70c98da618e2b8621a254589ff8a6c55e10ec9/oss-engineering/review-queue)
preserves the original handoff. On resumption, all 69 worker assignments across
ranks 2–24 had been launched in waves by the end of the initial review pass.
Three workers could run concurrently. Additional verification is recorded by
rank. See the [contribution log](../portfolio/contribution-log.md).

## Arrow Rust replays

Use Rust 1.101.0 and the same locked dependencies on each side. For ranks
11 and 17–22 initialize test data in both worktrees with
`git submodule update --init`. Use separate Cargo targets for the two
release builds. The recorded comparisons used optimization level 2,
64 codegen units and CPU 3 where available. These are focused package
tests and Clippy checks. Follow upstream's full workspace, formatting,
spelling and benchmark guidance before submission.

## Checking the handoff itself

From the root of a full Oss checkout, run the [offline checker](recheck.py)
with Python 3.10+ and Git. Use Linux x86-64 for the recorded word sizes
and line endings. The command needs no upstream checkout or third-party
Python packages.

```bash
python3 -B oss-engineering/review-queue/recheck.py
```

It verifies the selected patch hashes, ZIP contents, review links, combined Arrow
test records, rank 1 report, 24 handoff rows and evidence catalog for
ranks 2–24. It also checks saved results at ranks 2–15, 17–22 and 24.
The [upstream check](UPSTREAM.md) recounts saved search results and path
intersections offline. It does not refresh GitHub or Jira.
Use `--verbose` for the underlying test and comparison output. It reads
archived results and runs local models and checker tests. Use the
individual replay instructions to rebuild the upstream code or collect
new measurements.

### Individual checks

From this directory, run `python3 verify.py` with Python 3.10+ and Git.
It checks ranks 2–24 against [the catalog](catalog.json), validates log
archives, compares stored checksums, parses patch paths and recomputes
paired measurement summaries. It also checks explicit upstream revisions and
SHA-256 records that name a package file, the shared `paired.py` driver, an
archived log or a known source file under `base/` or `after/`. It does not
verify external dependencies or rerun experiments. Run
`python3 -B -m unittest -v test_verify` for 12 offline checks. These include
all 24 handoff links and stage counts, duplicate measurements, omitted
patches and mismatched evidence.

To check the selected Spark patch, point `BASE` at a clean checkout
of `90c2e97b` and run `python3 -B pick.py --case 10 --source "$BASE"`
from this directory. [pick.py](pick.py) copies the touched files, applies
[the current patch](10-spark/current/optimizer.diff) in a temporary
directory and checks the resulting hashes. [verify.py](verify.py) uses
the original experiment and its earlier base from the catalog.
A successful integrity check does not run any upstream tests.

[Rank 1](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md)
has its own verification record. To check the recommended List and LargeList
patches and their saved results from here, run the existing report tests.

```bash
(
  cd ../benchmarks/scripts &&
  python3 -B -m unittest -v test_report.ReportTest.test_list_only_verification test_report.ReportTest.test_list_only_report_and_draft
)
```

Large build directories, dependency caches,
generated data and local machine settings are excluded. The scripts recreate
the fixtures. [Measurement conventions](README.md#reading-the-evidence)
explain alternating pairs and timing limits on the shared host.
