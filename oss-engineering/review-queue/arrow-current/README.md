# List and LargeList on Arrow Rust 709214c

[Review queue](../HANDOFF.md) · [Combined check](../ARROW.md) · [Selected pair](../../implementation/arrow-rs-sort-sliced/list-only/) · [Issue and PR draft](../../pull-requests/arrow-rs-sort-sliced/list-only-draft.md)

The [selected Arrow revision](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7)
matches both original source blobs in the List-only patch. Two
disposable local commits isolate this contribution. The baseline contains
`0001-bench.diff` and the candidate adds `0002-fix.diff`. Neither tree
contains the other review-queue changes. Both trees include the four
Criterion cases. The new measurements use separate release probes.
The [original Criterion results](../../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md)
remain tied to Arrow `aa1980e4`.

| Local commit | Tree | Contents |
|---|---|---|
| `a452a83b` | `de21e4365008ba7785c8e02265d87490acf6c05c` | Benchmark |
| `0e67fe17` | `2d1a90c2c016fff1219f0f6df032c8c36536802e` | Benchmark and sort change |

The [input hashes](inputs.txt) identify the exact trees and harnesses.
Both standalone harnesses use the same 63 dependency entries, including
eight local Arrow crates. Their locked dependencies differ from Arrow's
workspace lock at eleven external package entries, including target-specific
packages. Both sides use the same lock for each comparison.

## Ordering and limits

The [historical differential checker](../../reviews/arrow-rs-sort-sliced/harness/correctness-fuzzer/)
replayed the same 400,000 seeds on each tree, including 100,000 List inputs,
100,000 LargeList inputs and 200,000 ListView controls. Both builds returned
zero oracle mismatches and zero panics. The [comparison](comparison.txt)
matched all 94,774,444 bytes, including the observed ordering of ties.
The SHA-256 also matches the [December 27–28 replay](../../reviews/arrow-rs-sort-sliced/round2/list-only.md#independent-ordering-model).
Those earlier seeds are counted once. Equal rows have no stability guarantee.
Deliberately wrong sort options failed on 7,268 of 20,000 controls.

The [supplementary probe](limits.rs) exercises both offset widths with a sliced
child, a slice of a slice, a hidden value under a null row, an empty row,
a null element, a zero-length parent and an empty child span starting above zero.
It checks all four ordering options against explicit row indices for limits
zero through seven and no limit. A second check uses independent lexicographic
comparisons of raw Int64 rows to validate both sliced and compact inputs
with limits 0, 1, 17, 4,096 and 4,097 and no limit.

## Cost and controls

Variable cases use Int64 lists of length 0–8. All variable and fixed cases
have 4,096 rows. Singleton rows have one element.

| Shape | Limit | Baseline µs | Revised µs | Paired change | Faster |
|---|---:|---:|---:|---:|---:|
| List, one singleton row | All | 0.2845 | 0.3695 | +20.3% | 2/10 |
| List, 8 singleton rows | All | 0.6300 | 0.6450 | -6.0% | 6/10 |
| List, 64 singleton rows | All | 5.4960 | 4.2375 | +3.4% | 5/10 |
| List, unsliced variable | All | 1,249.1 | 870.4 | -6.0% | 6/10 |
| List, sliced variable | All | 71,314.5 | 897.7 | -98.7% | 10/10 |
| List, compact variable | All | 1,082.1 | 1,038.7 | +2.4% | 5/10 |
| List, sliced fixed | All | 75,381.7 | 764.8 | -98.9% | 10/10 |
| List, sliced fixed | 1 | 79,418.3 | 579.9 | -99.2% | 10/10 |
| List, compact fixed | All | 952.6 | 1,080.6 | +1.3% | 5/10 |
| List, compact fixed | 1 | 640.2 | 604.5 | +0.1% | 5/10 |
| LargeList, sliced fixed | All | 72,581.4 | 798.8 | -98.8% | 10/10 |
| LargeList, sliced fixed | 1 | 78,127.2 | 755.6 | -99.1% | 10/10 |
| LargeList, compact fixed | All | 856.9 | 880.4 | +8.1% | 4/10 |
| LargeList, compact fixed | 1 | 664.7 | 841.2 | -2.1% | 6/10 |

All 50 sliced pairs improved, including the single-result cases. The compact
controls split evenly at 25 wins in 50 pairs. The one-row control ran slower
in eight pairs, with paired changes from −10.1% to +95.5%. Callers sorting
one-row or already compact batches gain no reduction in ranked child length.
For a fixed slice the change ranks 16,384 values instead of 1,048,576.

For the variable Int64 slice at both offset widths, requested bytes per sort changed from 21,139,088 to 461,860 and allocation calls from 6 to 7. The compact List stayed at 461,748 bytes in 6 calls.
The allocation probes count requested sizes including reallocations. See
[baseline](alloc-base.tsv) and [candidate](alloc-cand.tsv) for both widths,
different child types, full inputs and ListView controls.

The [time records](timings.json) include ten alternating process pairs per
case. All cases use one logical CPU. Each reported side is the median of
ten process medians. Changes use the median of the paired ratios minus one.
The original timing probe rotates through 64 inputs. Its process median uses
41 batch means after 300 ms of warm-up. The fixed-width probe repeats one
input for 21 batch means after 200 ms of warm-up. It uses 4,096 four-element
Int64 rows starting at row 131,072 of 262,144. Both widths use the same values.
Compact inputs use `minify` before timing. Every call includes output disposal.

The shared CPU throttling counter advanced in 280 of 280 process windows. The memory limit counter advanced in 0 windows. The median process CPU time was 65.3% of elapsed time.
We kept all pairs. The event counters cover the entire group and cannot
attribute an event to one process. Treat small changes cautiously.

## Replay

For an offline check of the stored results, run `python3 -B check.py` in this
directory. It verifies the tracked input hashes, saved comparisons, allocation
case coverage and timing table. It does not rebuild the index files.

From this directory in a checkout of Godostroyer/oss, use Linux, Rust 1.101.0,
Python 3.11 or newer, Git and a local Arrow Rust checkout containing the selected
commit. Set `ARROW_SOURCE` to that checkout. The replay creates fresh local
commits inside a disposable clone. It never changes the source checkout.

```bash
set -euo pipefail
oss="$(git rev-parse --show-toplevel)/oss-engineering"
fuzzer="$oss/reviews/arrow-rs-sort-sliced/harness/correctness-fuzzer"
run=$(mktemp -d)
work="$run/work"
cpu=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
unset CARGO_TARGET_DIR
export CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_RELEASE_DEBUG=0
bash prepare.sh "$oss" "$ARROW_SOURCE" "$work"
taskset -c "$cpu" sh "$fuzzer/compare.sh" "$work/base" "$work/cand" "$work/comparison" 400000
taskset -c "$cpu" bash controls.sh "$oss" "$work" "$run/results" "$cpu"
python3 -B measure.py "$run/results/timings.json"
```

The recorded builds used cached dependencies and `CARGO_NET_OFFLINE=true`.
To validate the stored sample counts, pair order and fixed-width medians
without rebuilding, run `python3 -B measure.py timings.json`.
