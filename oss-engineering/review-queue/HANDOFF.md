# Contribution handoff

**30 December 2026 · [codex/finish-arrow-sort](https://github.com/GODOSTROYER/Oss/tree/codex/finish-arrow-sort)**

**20** ready for owner review, **2** ready as feedback on existing PRs, **2** for comparison. **Zero upstream submissions or merges** are recorded for this work.

The [inventory](../research/repository-inventory.md) covers 83 screenings of
81 repositories. The [ranking](../research/ranked-opportunities.md) records
46 leads and **24 qualified contributions**, including profiling discoveries.
Rank 24 groups two patches. Count it once. See the [upstream references](UPSTREAM.md)
for overlapping work and prior proposals.

| Stage | Ranks | Count | Meaning |
|---|---|---:|---|
| Review | 1, 2, 5, 6, 7, 8, 9, 10, 12, 13, 14, 15, 16, 18, 19, 20, 21, 22, 23, 24 | 20 | The owner can review the independent patch, tests and measured tradeoffs. |
| Feedback | 3, 4 | 2 | Review the evidence and proposed tests with the author of the linked PR. The original alternative stays archived. |
| Comparison | 11, 17 | 2 | The measurements are useful, but another contributor has overlapping work. Coordinate first. |

## All 24 contributions

Open a contribution to see its exact revision, patch, test results, replay instructions
and limitations. Smaller is better for operation counts. Timings are workload-specific.

| Rank | Contribution | Stage | Evidence | Decision or next check |
|---|---|---|---|---|
| 1 | [Arrow Rust · sort sliced List and LargeList arrays](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md) | Review | 8,912 tests passed and 34 were ignored. Sort indices matched for 200,000 List and LargeList inputs and 200,000 ListView controls. | Keep ListView separate. The broader version slowed some unsliced inputs. |
| 2 | [Calcite · join planning](02-calcite/) | Review | Six native tests and 11 populated queries passed. All 13 estimates and 7,488 sort inputs per build matched expectations. Four-table expressions fell from 80,812 to 26,363. | Review [ordering and distribution](02-calcite/traits/). Keep limit-rule selection separate. |
| 3 | [Datasets · streamed JAX weights and TensorFlow IDs](03-datasets/) | Feedback | Two public API regressions reproduced on PR 9426. The follow-up matched 676 checks across three backends. | Review [the tests and follow-up](03-datasets/review-9426/) with the author. PR 9416 matched the 199 NumPy checks. |
| 4 | [Polars · LazyFrame IPC chunk compatibility](04-polars/) | Feedback | All 63 reads matched across three writers and readers at the same schema fingerprint. PyArrow checked 2,958,755 rows. The PR wrote 77 chunks for a 20 MB IPC payload. | Review [the compatibility test](04-polars/review-31832/) against PR 31832. Polars requires human verification and authorship of upstream messages. |
| 5 | [Vortex · dictionary takes](05-vortex/) | Review | 6,887 library tests passed, one ignored. Both builds passed 14 release tests. In the matched sweep, all five patched ALP expansions ran faster in every pair. | Review patched ALP first. Near-equal plain ALP and ZigZag can cost more memory. The sweep does not establish a universal threshold. |
| 6 | [Dagster · avoid repeated cron freshness validation](06-dagster/) | Review | 354 tests passed, including 16 local gRPC cases. The bound matched 49,345 daily gaps. A 400-year calendar check matched all 18 recorded outcomes. | Review [the six UTC calendars](06-dagster/current/) and the conservative bounds. Local daylight transitions use the existing sampler. |
| 7 | [Pinot · nullable scans](07-pinot/) | Review | 17 modules built and all 99 invocations passed. With a 1% index, reads fell from 235,721 to 2,353 for 1,180 rows. Another 4,092 nested scans matched per build. | Check the [selected source overlay](07-pinot/current/) and confirm part 2 scope with Pinot maintainers. |
| 8 | [Tokenizers · word cache storage](08-tokenizers/) | Review | 295 library tests passed, or 296 with PR 2929. The cache released 25,165,808 more bytes after a 6 MiB spill was evicted. | Review [the word cache change](08-tokenizers/word-cache/) and extra allocations on alternating spills. The original scratch buffer patch overlaps PR 2929. |
| 9 | [Zarr · cancellable raw format 2 reads](09-zarr/) | Review | 3,486 tests passed with 34 skips and two expected failures. All 36 sparse-batch outcomes matched. CPU time fell in 68 of 72 pairs against stock. | Review the [cancellation results](09-zarr/current/) and the CPU cost of yielding, especially at a concurrency cap of one. |
| 10 | [Spark · nested SQL expressions](10-spark/) | Review | 399 tests passed on the master overlay and 398 on the runtime-matched overlay. All 185 outcomes matched per comparison. Of 64 growth measurements, 29 fell and 35 were unchanged. | Check [the two builds](10-spark/current/) and scope. Failing CASE and column DELETE still grow exponentially. |
| 11 | [Parquet · wide dictionary pages](11-parquet/) | Comparison | 2,442 tests passed, nine ignored. Six paired runs across 24 workloads found a repeated UTF-8 slowdown. | [PR #12947](https://github.com/apache/arrow-rs/pull/12947) covers binary dictionaries. Coordinate before further work. |
| 12 | [Delta Kernel · incremental scan keys](12-delta/) | Review | 11,030 tests passed, 15 ignored. Median live bytes fell 5.2% to 49.9% across five workloads. Each workload made fewer allocation calls in all six pairs. | Review the [hashing tradeoff](12-delta/visitor/) and pruned re-adds in [issue 4683](https://github.com/delta-io/delta-kernel-rs/issues/4683). |
| 13 | [Karpenter · reduce termination polling](13-karpenter/) | Review | On `1d3c5062` the full build, targeted vet, 123 Kubernetes specs and 13 interval cases passed. Earlier runs covered 60 simulations and a 29.998 s cleanup lag after restart. | Review the [timing boundary](13-karpenter/restarts/) and acceptable delay. A polling cap cannot bound queue delays. |
| 14 | [Airflow · scan socket fragments once](14-airflow-reader/) | Review | 22 SDK tests, three real-socket cases and 22,500 comparison traces passed on current main. One fragmented line needed 65,542 searched bytes instead of 33,593,350. | Review the [current checks](14-airflow-reader/current/). Process shutdown and end-to-end log loss remain separate. |
| 15 | [Ballista · pipeline backpressure](15-ballista/) | Review | Both native tests and ten checker tests passed. Nine runs, 128 partition triples and 11 controls checked twice. | Decide whether to propose the skew benchmark and delivery tests independently of changes to the writer. |
| 16 | [Ray v1 · repeated demands](16-ray-demand/) | Review | 67 tests passed and 10,009 cases matched per seed. Across 18 local cluster comparisons, decisions matched. Fit checks fell from 258 to 46 on the full queue at cap 64. | Confirm continued v1 interest. Review [the cluster replay](16-ray-demand/cluster/) alongside mixed timings on distinct requests. |
| 17 | [Arrow Rust · Base64](17-base64/) | Comparison | 492 native tests passed. The strict decoder accepted both offset widths. Sparse encode, sparse decode and sliced decode ran faster in all 12 pairs. | Coordinate with [PR #12910](https://github.com/apache/arrow-rs/pull/12910). Review strict engine errors and slower dense and alternating decodes. |
| 18 | [Arrow Rust · ListView concatenation](18-listview/) | Review | 652 tests passed. Nine workloads matched on x86-64 and 32-bit WASI. Joining 32 slices cut child length by 32× and ran faster in all 12 pairs. | Weigh this against the compact and near-full cases, slower in 9 and 10 pairs respectively. |
| 19 | [Arrow Rust · run-end extension](19-run-ends/) | Review | 115 tests passed. Both builds matched 648,960 requests on x86-64 and WASI. The 32-bit wide-tail failure was fixed. Six workloads were faster in all 12 pairs. | Review the early repeated range, slower in 8 of 12 pairs. The 32-bit test used WASI. |
| 20 | [Arrow Rust · dense unions](20-union/) | Review | 139 tests passed. Both builds matched 896 dictionary slices and 851,966 other encoded rows. Seven of 13 release inputs requested fewer bytes. Six, including the near-full case, matched. | Review the two-to-one cutoff. Coordinate with [PR #12235](https://github.com/apache/arrow-rs/pull/12235) on child nulls. |
| 21 | [Arrow Rust · dictionary comparisons and LIKE](21-dictionary/) | Review | 838 tests passed and 551,282 row checks matched per build. In 12 pairs, 42 of 77 main workloads improved every time. All 24 ordered-search records matched the model. | Check the bitmap cost, distinct LIKE regressions and the nine-key cycle beyond the eight-result cache. |
| 22 | [Arrow Rust · binary casts](22-casts/) | Review | All 856 tests passed on the current port. On the original pin, 13 IPC layouts had no growth. Short inline views ran faster in 32 of 36 pairs. | Use the [port for 709214c](22-casts/current/casts.diff). Review the extra 16 bytes on three-row inline outputs. |
| 23 | [Ray v2 · placement groups](23-ray-groups/) | Review | 633 tests passed. The scheduler matched in 18 local cluster comparisons. Deep copies fell from 30 to 22 on the full queue at cap 64. | Review [the cluster replay](16-ray-demand/cluster/) and recheck [PR 68679](https://github.com/ray-project/ray/pull/68679) on selector retries. |
| 24 | [Airflow · serialized Dags and log field checks](24-airflow-cache/) | Review | On main, 181 tests passed for model refresh. Log masking passed 224 with one expected failure. Six-field substitutions fell from 384 to 12. | Review [model refresh](24-airflow-cache/model-refresh/) and [log fields](24-airflow-cache/log-refresh/) separately. The [warm-cache fix](24-airflow-cache/warm-path/) is specific to PR 80068. |

## Build and test coverage

All 24 ranks have executed tests. The scope differs by project.

- **16 compiled project or module builds** cover ranks 1, 2, 4, 5, 7, 8, 11,
  12, 13, 15 and 17–22. Rank 1 includes a complete Rust workspace test run.
  The other ranks use selected packages, suites or individual tests.
- **Three Python projects** ran pytest from source for ranks 3, 6 and 9.
- **Three sets of modified source files** ran against separately built
  runtimes. Rank 10 compiled the Scala optimizer changes against Spark
  snapshot JARs. Ranks 14 and 24 ran the Airflow changes in installed
  environments.
- **Two Ray scheduler changes** at ranks 16 and 23 used project tests
  with a pinned binary distribution. Both also replayed demand captured from
  a local cluster across three worker caps.

Review status includes the measured tradeoffs and any known upstream
overlap. No rank is marked as having passed a project's full upstream CI.

## How to review

1. Start with one rank. Keep this repository available because some replay scripts use the earlier investigation harnesses.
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

It verifies the saved rank 1 report and patch hashes, the 24 handoff rows
and the evidence catalog for ranks 2–24. It also runs the Python checks
for selected records at ranks 2–10, 12, 13, 15, 17–22 and 24.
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

To check a patch against one unmodified
checkout, run `python3 verify.py --case 10 --source "$BASE"` with the
corresponding rank and base. The verifier copies only touched files to a
temporary directory, applies the patch and checks the resulting file hashes.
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
