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

@@CRITERION@@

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

@@TIMING@@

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

@@MIXED@@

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

@@ALLOCATIONS@@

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

@@INSTRUCTIONS@@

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
@@RELEASED@@

The parent took 65.7–125.8 ms. The 32 slice calls took 1.17–1.36 seconds
in total. Every process ran the parent first. These are illustrative runs on
released code. They do not estimate the time saved by the patch.

## 7. Timing conditions

The [environment](../environment/environment.md) is a shared VM. Timed processes
used CPU 3 in sequence, after builds and simulations. The canary ran 20 arithmetic
and random-read trials before and after the series. It cannot exclude fluctuations
between the two checks. Treat small changes, especially those with ranges crossing
zero, as inconclusive.

@@CANARY@@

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
