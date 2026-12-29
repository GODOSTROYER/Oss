# Contribution handoff

**29 December 2026 · [codex/finish-arrow-sort](https://github.com/GODOSTROYER/Oss/tree/codex/finish-arrow-sort)**

**10** ready for owner review, **3** for comparison, **11** awaiting updated evidence. **Zero upstream submissions or merges** are recorded for this work.

The [inventory](../research/repository-inventory.md) covers 83 screenings of
81 repositories. The [ranking](../research/ranked-opportunities.md) records
46 leads and **24 qualified contributions**, including profiling discoveries.
Rank 24 groups two patches. Count it once.

| Stage | Ranks | Count | Meaning |
|---|---|---:|---|
| Review | 1, 3, 6, 7, 9, 13, 14, 16, 20, 23 | 10 | A patch, checks, evidence and draft are ready for the owner's decision. |
| Comparison | 8, 11, 17 | 3 | The measurements are useful, but another contributor has overlapping work. Coordinate first. |
| Checkpoint | 2, 4, 5, 10, 12, 15, 18, 19, 21, 22, 24 | 11 | The patch has a specific check pending. See its evidence and next step below. |

## All 24 contributions

Open a contribution to see its exact revision, patch, test results, replay instructions
and limitations. Smaller is better for operation counts. Timings are workload-specific.

| Rank | Contribution | Stage | Evidence | Decision or next check |
|---|---|---|---|---|
| 1 | [Arrow Rust · sort sliced List and LargeList arrays](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md) | Review | 8,912 tests passed and 34 were ignored. Sort indices matched for 400,000 arrays. | Keep ListView separate. The broader version slowed some unsliced inputs. |
| 2 | [Calcite · join planning](02-calcite/) | Checkpoint | Five Maven replay tests and three order checks passed. Four-table expressions fell from 80,812 to 26,363. | Verify the six native candidate tests with top-down planning enabled. |
| 3 | [Datasets · format nested lists for NumPy, JAX and TensorFlow](03-datasets/) | Review | 676 formatter comparisons matched across three backends. | Review backend-specific conversion limits and whether to split the change. |
| 4 | [Polars · LazyFrame serialization](04-polars/) | Checkpoint | 66 plan and 43 utility tests passed, plus wire checks. | Finish both release builds and compare round trips. |
| 5 | [Vortex · dictionary takes](05-vortex/) | Checkpoint | 6,879 tests passed, one ignored. | Finish the paired run and check error behavior on unused nested values. |
| 6 | [Dagster · avoid repeated cron freshness validation](06-dagster/) | Review | 295 tests passed. Repeated cron sampling fell. | Review the UTC lower bound and avoid duplicating cache work. |
| 7 | [Pinot · nullable scans](07-pinot/) | Review | 17 modules built and 99 invocations passed. Selective reads fell from 235,721 to 2,353 for 1,180 rows. | Discuss part 2 scope with the Pinot maintainers before submission. |
| 8 | [Tokenizers · scratch buffers](08-tokenizers/) | Comparison | 234 default, 234 minimal and 297 all-feature tests passed. The 6 MiB repeat slowed in six of six pairs. | [PR 2929](https://github.com/huggingface/tokenizers/pull/2929) covers scratch retention. Separate the word-cache tradeoff. |
| 9 | [Zarr · raw format 2 chunks](09-zarr/) | Review | 3,363 tests passed. Raw reads avoided 233 worker submissions. All 361 writes and 128 codec reads kept theirs. | Review the read-only scope. Repeat latency tests on a quiet host because even the identical-code control varied. |
| 10 | [Spark · nested SQL expressions](10-spark/) | Checkpoint | Both versions compiled. The candidate passed 388 tests in 13 suites with one ignored. | Finish the paired SQL, scalar and growth comparisons on the rebuilt overlays. |
| 11 | [Parquet · wide dictionary pages](11-parquet/) | Comparison | 2,442 tests passed, nine ignored. Six paired runs across 24 workloads found a repeated UTF-8 slowdown. | [PR #12947](https://github.com/apache/arrow-rs/pull/12947) covers binary dictionaries. Coordinate before further work. |
| 12 | [Delta Kernel · incremental scan keys](12-delta/) | Checkpoint | Test executable built and heap fixtures generated. | Finish both test targets and run the four heap workloads. |
| 13 | [Karpenter · reduce termination polling](13-karpenter/) | Review | 123 Kubernetes specs, 13 interval cases and 60 simulations. | Decide how much extra cleanup delay is acceptable. |
| 14 | [Airflow · scan socket fragments once](14-airflow-reader/) | Review | 11 tests and 22,500 matching reader traces. | Keep the socket reader independent of trigger finalization. |
| 15 | [Ballista · pipeline backpressure](15-ballista/) | Checkpoint | 524,288 fixture rows checked. Rust build interrupted. | Build and run the benchmark and skew test. This package covers instrumentation and tests only. |
| 16 | [Ray v1 · repeated demands](16-ray-demand/) | Review | 67 passed. Two seeds each matched 10,009 cases. Identical warning counts traced to the mocks and clock. | Confirm continued v1 interest. Distinct shapes kept the same fit count and had mixed timings. |
| 17 | [Arrow Rust · Base64](17-base64/) | Comparison | 490 passed. A separate strict engine rejected the saved two-byte output buffer. | Do not submit this diff. Coordinate on [PR 12910](https://github.com/apache/arrow-rs/pull/12910) and check the engine’s capacity contract. |
| 18 | [Arrow Rust · ListView concatenation](18-listview/) | Checkpoint | 652 tests and seven length controls passed. The 32-slice child shrank from 8,388,608 to 262,144 elements. | Measure smaller and full-span inputs with the expanded release probe. |
| 19 | [Arrow Rust · run-end extension](19-run-ends/) | Checkpoint | 115 tests plus 648,960 independent range requests per version. Wide Int64 tails passed on x86-64. | Measure the revised whole, small and scattered range controls. |
| 20 | [Arrow Rust · dense unions](20-union/) | Review | 138 tests plus 896 slice checks per version. Repeated-offset allocations fell from 296.53 to 4.38 MB per pass. | Assess the 5.3% near-full allocation increase and coordinate with [PR #12235](https://github.com/apache/arrow-rs/pull/12235). |
| 21 | [Arrow Rust · dictionary comparisons and LIKE](21-dictionary/) | Checkpoint | 836 tests and 526,386 expected rows checked per version. | Measure sparse thresholds, long repeated keys and the cost of the cache. |
| 22 | [Arrow Rust · binary casts](22-casts/) | Checkpoint | 496 tests and 200 IPC round trips. All 90 pairs with differing excluded bytes matched. | Measure dense and fallback cases under the new capacity limit. |
| 23 | [Ray v2 · placement groups](23-ray-groups/) | Review | 633 tests passed. Both trace sets and the two targeted selector retries matched. | Confirm a cluster workload and recheck [PR 68679](https://github.com/ray-project/ray/pull/68679) before integration. |
| 24 | [Airflow · reuse masking decisions and task reads](24-airflow-cache/) | Checkpoint | 222 masking tests passed. Overlapping task requests exposed stale reads in the earlier patch. | Check both lookup orders, writable refreshes, retained rows, compression and revised paired runs. |

## How to review

1. Start with one rank. Keep this repository available because some replay scripts use the earlier investigation harnesses.
2. Follow the [checkout steps](README.md#replay) and set `CASE` to that directory. Apply only its patches in a disposable checkout. Rank 1 has separate instructions.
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

From this directory, run `python3 verify.py` with Python 3.10+ and Git.
It checks ranks 2–24 against [the catalog](catalog.json), validates log
archives, compares stored checksums, parses patch paths and recomputes
paired measurement summaries. To check a patch against one unmodified
checkout, run `python3 verify.py --case 10 --source "$BASE"` with the
corresponding rank and base. The verifier copies only touched files to a
temporary directory, applies the patch and checks the resulting file hashes.
A successful integrity check does not run any upstream tests.

[Rank 1](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md)
has its own verification record. Large build directories, dependency caches,
generated data and local machine settings are excluded. The scripts recreate
the fixtures. [Measurement conventions](README.md#reading-the-evidence)
explain the six alternating pairs and timing limits on the shared host.
