# List and LargeList measurements, December 28, 2026

The [report](../../../candidate/arrow-rs-sort-sliced-list-only.md) compares the
benchmark-only and proposed sort kernels on the same Arrow revision, `aa1980e4`.
The [pins](../../../../repositories/pins.md) give both source trees.
The [verification record and logs](../../../../reviews/arrow-rs-sort-sliced/round2/list-only.md)
cover builds, tests and comparisons of indices.

| File | Contents |
|---|---|
| [criterion.zip](criterion.zip) | The complete output of `interleaved.py`. Ten pairs, four cases and two binaries give 80 estimates, 8,000 raw observations and 20 process logs. `meta.json` records ordering, timing, commands and executable hashes. |
| [harness.zip](harness.zip) | `default/` and `one/` contain allocation and instruction counts for the default release profile and one codegen unit. `default/` also has 200 timing summaries for ten full or tiny List cases. Each contains the median and minimum of 41 batches. The harness does not store those individual readings. |
| [mixed/count.json](mixed/count.json) and [mixed/time.json](mixed/time.json) | Nine ListView controls, each with 64 inputs. The instruction probe subtracts setup from 64 calls. Each of the 180 native timing runs records 21 batches as a call count and total nanoseconds. The index hashes match between builds. |
| [reproducer-arrow-60.3.0.txt](reproducer-arrow-60.3.0.txt) | Five independent process runs using the unmodified released crates. Whole-array and per-slice sorts have different outputs. |
| [canary-before.tsv](canary-before.tsv) and [canary-after.tsv](canary-after.tsv) | Twenty repetitions of each machine check on CPU 3 before and after native timing. Values are in milliseconds. |

From `oss-engineering/`, run `python3 benchmarks/scripts/list_only.py --check`
to compare the generated tables against the report. Keep fresh results in a new
directory. The [four-type measurements](../follow-up/) use a different candidate.
