# Sorting sliced List and LargeList arrays

The [narrower pair of diffs](../../implementation/arrow-rs-sort-sliced/list-only/)
changes only `sort_list` and adds four benchmarks. This experiment compares
benchmark commit `b49b9ba5` and fix commit `35ca7bba`, both built on Arrow
[`aa1980e4`](../../repositories/pins.md) with Rust 1.101.0. The benchmark,
tests and data are separate from [version 4](arrow-rs-sort-sliced-follow-up.md).

## 1. Single slices and their compact twins

The parent has 262,144 List rows of Int64. Each sliced input contains 4,096 rows
starting at row 131,072. One has four elements per row. The other uses variable
lengths and nulls. Each compact twin uses `minify` outside the measured sort.
These Criterion inputs use 32-bit offsets. LargeList is checked separately in the
allocation and randomized tests.

Each time is the median of ten process medians in microseconds per sort. Each
change is the median of ten candidate/baseline ratios minus one. Ranges give the
smallest and largest paired change. The first binary alternates and every round
is included. Raw [Criterion samples](../raw-results/arrow-rs-sort-sliced/list-only/criterion.zip)
contain 100 observations per case and process. The report checks each stored
median against the median of `times / iters`.

| Criterion case | Baseline µs | Proposed µs | Change (range) | Slower pairs |
|---|---:|---:|---:|---:|
| `sort sliced list<i64>[0-8] nulls to indices 2^12` | 32,000.10 | 479.57 | -98.4% (-98.6% to -98.3%) | 0/10 |
| `sort list<i64>[0-8] nulls to indices 2^12` | 475.27 | 486.50 | +2.2% (-7.2% to +11.8%) | 7/10 |
| `sort sliced list<i64>[4] to indices 2^12` | 38,495.83 | 565.77 | -98.5% (-98.8% to -98.3%) | 0/10 |
| `sort list<i64>[4] to indices 2^12` | 544.01 | 552.83 | 0.0% (-5.1% to +12.6%) | 5/10 |

All **20 sliced pairs** improved. At the median, sorting the variable-length
slice with nulls fell from 32.00 ms to 0.480 ms and sorting the fixed-length
slice fell from 38.50 ms to 0.566 ms. The median paired reductions were 98.4%
and 98.5%. On compact inputs, the apparent difference was smaller than the
variation across runs. The variable-length compact case was slower in seven
pairs. The four-element compact case split five each way.

[Resampling](../scripts/rounds.py) the ten paired ratios 10,000 times gives
rough 95% intervals for the compact median ratios of 0.9778–1.0567 for
variable lengths and 0.9790–1.0510 for four elements. Both include 1.0.
The corresponding slice intervals were 0.0139–0.0168 and 0.0137–0.0158.
These intervals illustrate variation across the recorded processes on one
machine. They cannot establish the impact on other hardware or applications.

## 2. Full Lists and small inputs

Ten cases were selected before measuring. The timing program rotates through
64 arrays per shape. The [harness archive](../raw-results/arrow-rs-sort-sliced/list-only/harness.zip)
contains 200 process summaries with the median and minimum of 41 batches each.
The individual batches are unavailable. These are ten paired rounds in the default
release profile, with the same comparison method as above. For very short calls
the unrounded times determine the percentages.

| Input | Baseline µs | Proposed µs | Change (range) | Slower pairs |
|---|---:|---:|---:|---:|
| `unsliced List<i64>[0-8] rows=4096` | 575.64 | 578.25 | +1.2% (-3.6% to +17.8%) | 6/10 |
| `unsliced List<i64>[0-8] 10% null elements rows=4096` | 585.94 | 579.24 | -0.3% (-16.9% to +17.7%) | 5/10 |
| `unsliced List<i64>[0-8] 10% null rows rows=4096` | 566.07 | 584.44 | +0.2% (-6.5% to +8.0%) | 5/10 |
| `unsliced List<i64>[1] sorted child rows=4096` | 46.79 | 47.75 | -0.5% (-14.6% to +21.2%) | 5/10 |
| `unsliced List<bool>[1] rows=4096` | 68.75 | 72.80 | +3.9% (-7.0% to +19.4%) | 7/10 |
| `unsliced List<i64> all rows empty rows=4096` | 11.12 | 10.66 | -2.3% (-9.2% to +33.8%) | 3/10 |
| `unsliced List<utf8 16>[0-8] rows=4096` | 1,919.54 | 2,011.77 | +3.6% (-26.1% to +87.2%) | 7/10 |
| `tiny List<i64>[1] rows=1` | 0.17 | 0.17 | +3.3% (-15.4% to +13.1%) | 8/10 |
| `tiny List<i64>[1] rows=8` | 0.26 | 0.26 | +1.4% (-9.6% to +10.6%) | 6/10 |
| `tiny List<i64>[1] rows=64` | 2.04 | 1.99 | -0.2% (-17.3% to +22.1%) | 5/10 |

Every range includes faster and slower pairs. For the seven full-size inputs,
median changes ranged from −2.3% on all-empty rows to +3.9% on Boolean singletons.
The text case varied most, from −26.1% to +87.2%. At one row, eight of ten
pairs were slower, with a median increase of 3.3%. The calls take about 170 ns
each. A small cost on short inputs is plausible. The individual timing changes
are too variable to estimate that cost precisely.

## 3. ListView as a control

The source of `sort_list_view` is unchanged. This is a check on timing variation,
code placement and the test method. The cases match the [empty-row experiment](arrow-rs-sort-sliced-follow-up.md#2-isolating-the-empty-row-cost).
The driver compares every output index on 64 inputs per case, then records 21
batches per process for ten pairs. Cachegrind estimates the change in executed
instructions and simulated conditional branch misses per sort. Hardware branch
counters were unavailable. [Raw measurements](../raw-results/arrow-rs-sort-sliced/list-only/mixed/)

| Case | Before µs | After µs | Change (range) | Slower pairs | Δ instructions | Δ simulated misses |
|---|---:|---:|---:|---:|---:|---:|
| `full` | 260.26 | 269.20 | -1.2% (-6.3% to +38.4%) | 4/10 | 0.00% | +8 |
| `empty` | 13.02 | 12.67 | +0.6% (-14.6% to +9.9%) | 6/10 | 0.00% | 0 |
| `alternating` | 147.13 | 151.27 | +2.2% (-33.1% to +15.9%) | 6/10 | 0.00% | +6 |
| `shuffled` | 158.91 | 158.90 | +2.1% (-4.0% to +7.8%) | 7/10 | 0.00% | +5 |
| `shuffled-sorted` | 107.96 | 111.25 | +1.0% (-3.5% to +8.6%) | 8/10 | 0.00% | +2 |
| `uniform` | 611.41 | 612.28 | +0.3% (-11.2% to +9.9%) | 5/10 | 0.00% | +3 |
| `alternating-limit1` | 66.53 | 73.65 | +11.1% (-8.6% to +24.5%) | 8/10 | 0.00% | +3 |
| `shuffled-limit1` | 69.98 | 70.90 | +0.1% (-18.3% to +21.9%) | 6/10 | 0.00% | +3 |
| `uniform-limit1` | 468.51 | 467.95 | +1.4% (-8.4% to +9.8%) | 5/10 | 0.00% | +3 |

The executed instruction totals were identical for all nine cases. Simulated
branch misses changed by fewer than eight per call. The shuffled input that cost
version 4 an extra 24.7% had a paired median change of +2.1% here, with individual
changes from −4.0% to +7.8%. With a limit of one the median change was +0.1%.
Even with identical source and instruction counts, alternating rows with a limit
of one ran 11.1% slower at the median, with eight of ten pairs slower. The data
cannot isolate code placement from variation on the shared VM. These controls
show why a timing difference alone is weak evidence of a change in the algorithm.

## 4. Requested bytes and allocation calls

The [allocation probe](../../investigations/arrow-rs-sort-sliced/final/harness/src/bin/alloc.rs)
counts requests in the measured operation, including any `minify` named in the row.
The final four rows give totals over the stated number of slices. The child lengths
and null distributions here differ from the Criterion cases. The byte count
measures total requests, which can exceed the peak memory in use.

For the 4,096-row List and LargeList slices of Int64 with no nulls, requested
bytes fell **97.82%**, from 21,139,088 to 461,860. Each slice needed one extra
allocation, bringing the count to seven. A full-span compact List still requested
461,748 bytes in six calls. Over 128 slices, bytes fell from 2,697,414,656 to
29,418,072 while requests rose from 768 to 896. All ListView, compact and unsliced
control rows matched the baseline. The probes use both 32-bit and 64-bit offsets.

| Input | Before bytes | After bytes | Requests before → after |
|---|---:|---:|---:|
| `List<i64>[0-8], 2^12 rows of 2^18` | 21,139,088 | 461,860 | 6 → 7 |
| `LargeList<i64>[0-8], 2^12 rows of 2^18` | 21,139,088 | 461,860 | 6 → 7 |
| `ListView<i64>[0-8], 2^12 rows of 2^18` | 21,139,088 | 21,139,088 | 6 → 6 |
| `List<i64>[0-8], the same 2^12 rows compact` | 461,748 | 461,748 | 6 → 6 |
| `List<i64>[0-8], 2^12 rows of 2^18, minify then sort` | 610,888 | 610,888 | 13 → 13 |
| `List<i64>[0-8], unsliced 2^18` | 29,396,624 | 29,396,624 | 6 → 6 |
| `ListView<i64>[0-8], unsliced 2^18` | 29,396,624 | 29,396,624 | 6 → 6 |
| `List<i64>[0-8] 10% null elements, 2^12 rows of 2^18` | 37,887,088 | 721,588 | 24 → 19 |
| `LargeList<i64>[0-8] 10% null elements, 2^12 rows of 2^18` | 37,887,088 | 721,588 | 24 → 19 |
| `ListView<i64>[0-8] 10% null elements, 2^12 rows of 2^18` | 37,887,088 | 37,887,088 | 24 → 24 |
| `List<i64>[0-8] 10% null elements, the same 2^12 rows compact` | 721,476 | 721,476 | 18 → 18 |
| `List<i64>[0-8] 10% null elements, 2^12 rows of 2^18, minify then sort` | 872,744 | 872,744 | 27 → 27 |
| `List<i64>[0-8] 10% null elements, unsliced 2^18` | 46,144,624 | 46,144,624 | 24 → 24 |
| `ListView<i64>[0-8] 10% null elements, unsliced 2^18` | 46,144,624 | 46,144,624 | 24 → 24 |
| `List<bool>[0-8], 2^12 rows of 2^18` | 4,332,720 | 197,356 | 5 → 6 |
| `LargeList<bool>[0-8], 2^12 rows of 2^18` | 4,332,720 | 197,356 | 5 → 6 |
| `ListView<bool>[0-8], 2^12 rows of 2^18` | 4,332,720 | 4,332,720 | 5 → 5 |
| `List<bool>[0-8], the same 2^12 rows compact` | 197,252 | 197,252 | 5 → 5 |
| `List<bool>[0-8], 2^12 rows of 2^18, minify then sort` | 216,160 | 216,160 | 12 → 12 |
| `List<bool>[0-8], unsliced 2^18` | 12,590,256 | 12,590,256 | 5 → 5 |
| `ListView<bool>[0-8], unsliced 2^18` | 12,590,256 | 12,590,256 | 5 → 5 |
| `List<utf8 16>[0-8], 2^12 rows of 2^18` | 29,542,272 | 594,132 | 6 → 7 |
| `LargeList<utf8 16>[0-8], 2^12 rows of 2^18` | 29,542,272 | 594,132 | 6 → 7 |
| `ListView<utf8 16>[0-8], 2^12 rows of 2^18` | 29,542,272 | 29,542,272 | 6 → 6 |
| `List<utf8 16>[0-8], the same 2^12 rows compact` | 593,996 | 593,996 | 6 → 6 |
| `List<utf8 16>[0-8], 2^12 rows of 2^18, minify then sort` | 941,592 | 941,592 | 15 → 15 |
| `List<utf8 16>[0-8], unsliced 2^18` | 37,799,808 | 37,799,808 | 6 → 6 |
| `ListView<utf8 16>[0-8], unsliced 2^18` | 37,799,808 | 37,799,808 | 6 → 6 |
| `ListView<i64>[0-8], 2^12 rows taken from 2^18` | 21,139,088 | 21,139,088 | 6 → 6 |
| `List<i64>[0-8], 2^18 rows as 1 slices` | 29,396,624 | 29,396,624 | 6 → 6 |
| `List<i64>[0-8], 2^18 rows as 8 slices` | 176,452,736 | 29,397,912 | 48 → 56 |
| `List<i64>[0-8], 2^18 rows as 32 slices` | 680,645,120 | 29,401,944 | 192 → 224 |
| `List<i64>[0-8], 2^18 rows as 128 slices` | 2,697,414,656 | 29,418,072 | 768 → 896 |

## 5. Executed instructions

These are Cachegrind instructions per sort after subtracting process setup from
50 calls at 4,096 rows or 1,000 calls on tiny arrays. The 4,096-row `i64` inputs
use lengths 0–8, `sorted1` a presorted singleton per row and `bool1` one Boolean
per row. For tiny inputs the suffix is the row count. This probe uses variable
lengths for tiny arrays while the timing probe uses singletons. `view` cases exercise
the unchanged ListView function. Default refers to Cargo's release profile.
The second build sets `CARGO_PROFILE_RELEASE_CODEGEN_UNITS=1`.

In the default build, the five full-size List cases used **21 or 22 extra
instructions per call**. With one codegen unit, the random Int64 case added
8,217 instructions, about two per row. The same absolute increase cost 2.63%
on the much cheaper sorted-singleton input. With a single List row the two builds
needed 1.31% and 1.65% more instructions. Every measured ListView instruction
total was identical across each pair. These counts describe the tested binaries
and do not predict elapsed time on every processor.

| Input | Default before | After | Change | One unit before | After | Change |
|---|---:|---:|---:|---:|---:|---:|
| `list-i64` | 4,736,584 | 4,736,606 | +0.000464% | 4,701,713 | 4,709,930 | +0.175% |
| `list-i64-nullrows` | 4,609,371 | 4,609,393 | +0.000477% | 4,572,789 | 4,580,193 | +0.162% |
| `list-i64-nullelems` | 4,828,862 | 4,828,884 | +0.000456% | 4,754,227 | 4,762,444 | +0.173% |
| `list-sorted1` | 316,863 | 316,885 | +0.00694% | 312,741 | 320,958 | +2.63% |
| `list-bool1` | 589,678 | 589,699 | +0.00356% | 585,316 | 593,532 | +1.4% |
| `view-i64` | 4,764,543 | 4,764,543 | 0% | 4,700,999 | 4,700,999 | 0% |
| `view-i64-nullrows` | 4,635,203 | 4,635,203 | 0% | 4,572,791 | 4,572,791 | 0% |
| `view-i64-nullelems` | 4,726,439 | 4,726,439 | 0% | 4,623,131 | 4,623,131 | 0% |
| `view-sorted1` | 345,521 | 345,521 | 0% | 312,726 | 312,726 | 0% |
| `view-bool1` | 618,308 | 618,308 | 0% | 585,274 | 585,274 | 0% |
| `list 1` | 1,675 | 1,697 | +1.31% | 1,634 | 1,661 | +1.65% |
| `list 8` | 5,166 | 5,188 | +0.426% | 5,095 | 5,136 | +0.805% |
| `list 64` | 48,489 | 48,511 | +0.0454% | 47,966 | 48,119 | +0.319% |
| `view 1` | 1,682 | 1,682 | 0% | 1,633 | 1,633 | 0% |
| `view 8` | 5,222 | 5,222 | 0% | 5,094 | 5,094 | 0% |
| `view 64` | 48,934 | 48,934 | 0% | 47,962 | 47,962 | 0% |

## 6. Does the newer release still reproduce the problem?

This [standalone program](../../pull-requests/arrow-rs-sort-sliced/reproducer/)
uses unmodified crates from the **60.3.0 release**, Rust 1.100.1 and a separate
[lockfile](../../pull-requests/arrow-rs-sort-sliced/reproducer/60.3.0/Cargo.lock).
The program sorts one 262,144-row List and then each of 32 contiguous slices of
the same array. Each slice sees the same 1,048,576 child values. The two workloads
have different outputs. Use section 1 to compare identical work on two builds.
[Raw output](../raw-results/arrow-rs-sort-sliced/list-only/reproducer-arrow-60.3.0.txt)

| Run | Whole parent | 32 separate slices |
|---|---:|---:|
| 1 | 125.813746ms | 1.285568662s |
| 2 | 82.32084ms | 1.303040592s |
| 3 | 65.666617ms | 1.168819579s |
| 4 | 71.813648ms | 1.357549079s |
| 5 | 71.183713ms | 1.23334779s |

The parent took 65.7–125.8 ms. The 32 slice calls took 1.17–1.36 seconds
in total. Every process ran the parent first. These are illustrative runs on
released code. They do not estimate the time saved by the patch.

## 7. Timing conditions

The [environment](../environment/environment.md) is a shared VM. Timed processes
used CPU 3 in sequence, after builds and simulations. The canary ran 20 arithmetic
and random-read trials before and after the series. It cannot exclude fluctuations
between the two checks. Treat small changes, especially those with ranges crossing
zero, as inconclusive.

| Measurement | Samples | Min ms | Median ms | Max ms |
|---|---:|---:|---:|---:|
| arithmetic, before | 20 | 295.5 | 312.30 | 398.8 |
| reads, before | 20 | 72.6 | 81.05 | 291.6 |
| arithmetic, after | 20 | 310.5 | 339.50 | 436.5 |
| reads, after | 20 | 70.4 | 85.20 | 216.4 |

## 8. Verification and repetition

From `oss-engineering/`, verify the stored data and text without compiling Arrow.

```bash
python3 benchmarks/scripts/list_only.py --check
```

For fresh data create [both worktrees](../../repositories/pins.md#recreate-a-pair-of-trees)
with `variant=list-only`. Use the [test instructions](../../implementation/arrow-rs-sort-sliced/list-only/)
and finish all builds before timing. The following shell commands assume Linux, Git,
Rustup, Python 3.10+, Valgrind, GCC and `taskset`. Pick an allowed CPU on your host.
Use a fresh directory for each build pair.

```bash
cd "$oss"
H=investigations/arrow-rs-sort-sliced/final
R=pull-requests/arrow-rs-sort-sliced/reproducer/60.3.0
cargo +1.100.1 build --locked --release --manifest-path "$R/Cargo.toml"
out=$(mktemp -d)
cpu=3
timing='^(tiny List<|unsliced List<.* rows=4096$)'
gcc -O2 benchmarks/scripts/canary/canary.c -o "$out/canary"
for side in base cand; do
    (cd "$work/$side" && cargo bench --locked -p arrow --bench sort_kernel --features test_utils --no-run)
done
sh "$H/harness/build.sh" "$work/base" "$work/cand" "$out/build"
CARGO_PROFILE_RELEASE_CODEGEN_UNITS=1 sh "$H/harness/build.sh" \
    "$work/base" "$work/cand" "$out/build-one"
sh "$H/harness/measure.sh" "$out/build" "$out/default" 0 50 "$timing"
sh "$H/harness/measure.sh" "$out/build-one" "$out/one" 0 50 "$timing"
python3 "$H/mixed.py" count "$out/build" "$out/mixed"
taskset -c "$cpu" "$out/canary" 20 > "$out/canary-before.tsv"
taskset -c "$cpu" sh "$H/harness/measure.sh" "$out/build" "$out/default" 10 50 "$timing"
python3 "$H/mixed.py" time "$out/build" "$out/mixed" --rounds 10 --cpu "$cpu"
for i in 1 2 3 4 5; do
    taskset -c "$cpu" "$R/target/release/sort-sliced-list-repro"
done > "$out/reproducer-arrow-60.3.0.txt"
taskset -c "$cpu" python3 benchmarks/scripts/interleaved.py --base-dir "$work/base" \
    --cand-dir "$work/cand" --bench sort_kernel --filter list --rounds 10 --out "$out/criterion"
taskset -c "$cpu" "$out/canary" 20 > "$out/canary-after.tsv"
```

[Verification logs](../../reviews/arrow-rs-sort-sliced/round2/list-only.md) cover the
candidate's test suite and randomized comparisons. [list_only.py](../scripts/list_only.py)
renders [this template](arrow-rs-sort-sliced-list-only.template.md).
