# Contribution handoff

**Paused on 28 December 2026 at 20:04 UTC.** The owner asked to save the
work on `codex/finish-arrow-sort` and pause. All local builds and worker
assignments have stopped. Nothing is scheduled to run automatically.

The [inventory](../research/repository-inventory.md) covers 83 screenings
of 81 repositories. The [ranking](../research/ranked-opportunities.md)
records 46 leads and **24 qualified contributions**. The ranking also
includes discoveries from profiling. Rank 24 groups two separate patches.

| State at pause | Ranks | Count |
|---|---|---:|
| Already packaged for owner review | 1, 3, 6, 13, 14, 24 | 6 |
| Local checks passed, further review or measurement pending | 2, 4, 5, 7, 8, 9, 11, 16–23 | 15 |
| Earlier tests passed, latest edit awaits a rerun | 10 | 1 |
| Build or test run interrupted before a suite result | 12, 15 | 2 |

**22** ranks have a passing focused run on at least one version. The latest
Spark edit is excluded from the **21** with a passing run on the saved
version. These counts measure local work. There are no upstream submissions
or merges recorded for this work. See the [contribution log](../portfolio/contribution-log.md).

## Previously packaged

These six retain their existing review records. There is no new engineering
handoff for them.

| Rank | Review |
|---|---|
| 1 | [Arrow Rust · sort sliced List and LargeList arrays](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md) |
| 3 | [Datasets · format nested lists for NumPy, JAX and TensorFlow](03-datasets/) |
| 6 | [Dagster · avoid repeated cron freshness validation](06-dagster/) |
| 13 | [Karpenter · reduce termination polling](13-karpenter/) |
| 14 | [Airflow · scan socket fragments once](14-airflow-reader/) |
| 24 | [Airflow · reuse masking decisions and task reads](24-airflow-cache/) |

## Remaining work by rank

Every link opens the patch, base revision, evidence and replay instructions.
The first priorities on resumption are the Spark result mismatch and the
two incomplete builds. Keep the Zarr responsiveness finding visible when
reviewing throughput.

| Rank | Working copy | Evidence saved | First outstanding check or decision |
|---|---|---|---|
| 2 | [Calcite · join planning](02-calcite/) | Gradle test passed. Four-table expressions fell from 80,812 to 23,714. | Recheck the historical three-way top-down plan difference. |
| 4 | [Polars · LazyFrame serialization](04-polars/) | 66 plan and 43 utility tests passed, plus wire checks. | Finish both release builds and compare round trips. |
| 5 | [Vortex · dictionary takes](05-vortex/) | 6,879 tests passed, one ignored. | Finish the paired run and check error behavior on unused nested values. |
| 7 | [Pinot · nullable scans](07-pinot/) | Review draft, 99 tests and 15 workload shapes. | Confirm part 2 scope and repeat with a native reactor build and real segments. |
| 8 | [Tokenizers · scratch buffers](08-tokenizers/) | Three feature configurations passed. Allocator bytes and RSS diverged. | Check the retained-memory and repeat-input tradeoff before making an RSS claim. |
| 9 | [Zarr · raw format 2 chunks](09-zarr/) | 2,768 passed. All six repeated F-order write pairs showed longer timer gaps. | Narrow or defer inline writes and repeat the responsiveness checks. |
| 10 | [Spark · nested SQL expressions](10-spark/) | Earlier 386-test pass, then two ANSI mismatches in 84 queries. Latest production sources compiled. | Rerun all suites and boundary queries on the saved edit. |
| 11 | [Parquet · wide dictionary pages](11-parquet/) | 2,442 passed. Some full reads were slower. | Recheck binary and UTF-8 cutoff behavior with an idle CPU. |
| 12 | [Delta Kernel · incremental scan keys](12-delta/) | Test executable built and heap fixtures generated. | Finish both test targets and run the four heap workloads. |
| 15 | [Ballista · pipeline backpressure](15-ballista/) | 524,288 fixture rows checked. Rust build interrupted. | Build and run the benchmark and skew test. This package covers instrumentation and tests only. |
| 16 | [Ray v1 · repeated demands](16-ray-demand/) | 67 passed with warnings. 10,009 comparisons matched. | Recheck v1 interest, prior work and thread warnings. |
| 17 | [Arrow Rust · Base64](17-base64/) | 490 passed. Slice and sparse buffer reductions measured. | Check strict engine output capacity on two-byte unpadded input. |
| 18 | [Arrow Rust · ListView concatenation](18-listview/) | 650 passed. The 32-piece case retained 1/32 of the child elements. | Review the unrun limit tests and randomized controls. |
| 19 | [Arrow Rust · run-end extension](19-run-ends/) | 113 passed. Whole-array controls sometimes regressed. | Review small and whole-array costs independently. |
| 20 | [Arrow Rust · dense unions](20-union/) | 138 passed. Near-full allocation grew about 5.3%. | Review the extra pass and retained ranges. |
| 21 | [Arrow Rust · dictionary comparisons and LIKE](21-dictionary/) | 836 passed. Release build interrupted. | Finish the paired run including long repeated values. |
| 22 | [Arrow Rust · binary casts](22-casts/) | 491 passed. Short BinaryView results were mixed. | Review parent buffer retention and small-value controls. |
| 23 | [Ray v2 · placement groups](23-ray-groups/) | 633 passed. 1,006 matching traces including retries. | Review mutation isolation and overlap with PR 68679. |

## How to resume

1. Pick a single rank. Keep the entire repository available because some replay scripts use the earlier investigation harnesses.
2. Use the [checkout steps](README.md#replay) with that directory as `CASE`. Each folder contains the pinned upstream Git revision and one or more patch files. Only those patches belong in a disposable upstream checkout.
3. Read that rank's results and limitations. Run its commands in a new output directory. Preserve the saved results separately when changing the patch. In particular, the previous Spark logs and earlier Zarr timings describe earlier versions.
4. Review the owner decision, project rules, attribution, current issue status and overlapping work before any external action. These AI-assisted materials are for the owner's review. Publishing to this repository did not contact any upstream project.

The original request called for three independent assignments per remaining
rank. 63 of 69 assignments started in waves with three worker slots. The
last wave on rank 18 stopped at the pause. Its unrun suggestions are under
`proposals/`. The two sets of three reviews for ranks 19 and 22 had not
started. They cover implementation, test cases and measurement quality.
This is separate from the local builds and tests already recorded for both.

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
