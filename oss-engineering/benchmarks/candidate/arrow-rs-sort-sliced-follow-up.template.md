# Repeat measurements and the cost of mixed empty ListView rows

**Version 4 has a repeatable regression on a compact ListView with shuffled empty rows.**
The median paired cost rose 26.0% at `11f2fdb6` and 24.7% at `aa1980e4`.
All 20 pairs were slower. Alternating the same number of empty rows with the same
single-element rows cost 4.0% and 0.6% respectively. The original design goal of
avoiding measurable slowdowns on unsliced arrays is unmet for this case.

These are the December 27–28 runs on [a second x86-64 VM](../environment/environment.md).
Read them alongside the [original report](arrow-rs-sort-sliced.md).
All measurements use Cargo's default release or bench profile on the corresponding
[Arrow revision](../../repositories/pins.md). No times were pooled across machines,
compilers or experiments.

## 1. Eight benchmarks on newer main

Both worktrees start at `aa1980e4` with Rust 1.101.0. The baseline adds the benchmarks
only. Version 4 adds the original fix. A sliced input has 4,096 rows of a 262,144-row
parent. Its compact twin is built with `minify` outside the timed operation. Each
workload has ten paired rounds with the first binary alternating. The
[archive](../raw-results/arrow-rs-sort-sliced/follow-up/criterion.zip) includes every
100-sample Criterion run and its stdout.

In all timing tables, each side is the median of ten process medians in microseconds
per call. Change is the median of the ten after/before ratios minus one. Its range
contains the smallest and largest changes. A slower pair has a ratio greater than
one. Medians in the first two columns need not give the paired percentage.

@@CRITERION@@

All **40 sliced pairs** improved. The median paired reductions were 98.4–98.5%,
consistent with the large gains in the original series. The compact controls
ranged from −1.4% to +5.0% at the median. Each included both faster and slower
pairs. The compact variable-length ListView was slower in eight of ten pairs.
Its rough 95% bootstrap interval for the median ratio was 1.0075 to 1.0625.
The other three compact intervals included 1. These intervals resample ten pairs
as if independent. They do not account for host drift or multiple comparisons.
The mixed cases below isolate a further risk.

## 2. Isolating the empty-row cost

[The test program](../../investigations/arrow-rs-sort-sliced/final/harness/src/bin/mixed.rs)
makes 64 deterministic inputs per case. Each has 4,096 valid ListView rows with
Int64 elements, no nulls and no unused child prefix or suffix. It sorts ascending.
Each process warms up for 150 ms and times 21 batches of whole 64-array rotations.
Before either counting or timing, [the driver](../../investigations/arrow-rs-sort-sliced/final/mixed.py)
compares **every output index** between the two binaries for all cases. No output
differed.

| Case | Rows |
|---|---|
| `full` | One random Int64 per row |
| `empty` | Every row empty, child length zero |
| `alternating` | Empty, singleton, empty, singleton, continuing for 4,096 rows |
| `shuffled` | Exactly the same 2,048 child values, with the empty positions shuffled |
| `shuffled-sorted` | Shuffled positions with a presorted child |
| `uniform` | Pseudorandom lengths from zero through eight |
| `-limit1` suffix | Same input with `limit = Some(1)`, so ranking still runs |

Cachegrind 3.28.1 ran once with zero calls and once with 64. We subtract the first
total from the second and divide by 64. The last two columns show the percentage
change in executed instructions (`Ir`) and the absolute difference in **simulated**
conditional branch misses (`Bcm`) per sort, rounded to whole misses. They cover the
whole process after setup subtraction. They do not measure a processor's branch
counters or isolate a single machine instruction.

### Original pin, Rust 1.100.1

[Raw count and timing records](../raw-results/arrow-rs-sort-sliced/mixed/)

@@PINNED@@

### Newer pin, Rust 1.101.0

[Raw count and timing records](../raw-results/arrow-rs-sort-sliced/follow-up/mixed-current/)

@@CURRENT@@

For the shuffled case, the instruction totals fell slightly on both builds while
the simulator added about one miss per row. The extra time persisted with a
presorted child and with a limit of one. In the newer build all ten pairs were
slower for each of these three cases. The alternating and uniform cases did
not show the same consistent penalty. A workload containing empty lists can
therefore be sensitive to their arrangement. The fraction of real workloads
with the shuffled pattern is unknown.

## 3. Alternatives for empty ListView rows

The next two tables start from **the exact same version 4 executable** on the
original pin. Their before column is already patched. Each comparison is separate,
so do not combine the percentages to estimate an effect versus upstream.

### Plain conditionals

[conditional.diff](../../investigations/arrow-rs-sort-sliced/final/conditional.diff)
selects neutral bounds for empty rows and a zero start in the mapping loop.
[Raw records](../raw-results/arrow-rs-sort-sliced/follow-up/mixed-alternative/)

@@ALTERNATIVE@@

This form left the simulated miss count on shuffled rows essentially unchanged.
Timing changed by −2.3% with a range from −14.0% to +18.0%. All-empty rows cost
14.4% more at the median. There is no convincing reason to prefer it.

### Rust selection hint

[select.diff](../../investigations/arrow-rs-sort-sliced/final/select.diff) uses
`std::hint::select_unpredictable` in the bounds pass and mapping loop. For an empty
row, it substitutes the minimum offset **before** subtraction. The compiler is
free to implement the hint differently on other targets.
[Raw records](../raw-results/arrow-rs-sort-sliced/follow-up/mixed-select/)

@@SELECT@@

All ten pairs improved for each shuffled case. Simulated misses fell by about
4,100 per sort while instructions increased. But on all-empty inputs the median
went from 10.63 to 18.02 µs, a 67.5% paired increase, and all ten pairs were
slower. These results support a branch-related cost without proving exact
hardware behavior. Neither experimental diff is included in version 4.

### Testing the ends of the row sequence first

A separate [implementation experiment](../../investigations/arrow-rs-sort-sliced/final/endpoints.diff)
checks the last nonempty row, then scans from the start until the bounds reach
both ends of the child. When the span is the entire child, it reuses the child
and avoids treating empty rows separately in the mapping loop. This variant
also includes the List-only improvements to `sort_list`. The following cases
all call `sort_list_view`.

Here **before is the unmodified kernel** with benchmark commit `e9b9a5e9` on
`aa1980e4`. The after column uses `f8d40d4a`. Both binaries were rebuilt with
[four extra cases](../../investigations/arrow-rs-sort-sliced/final/rotated-harness.diff).
The rotated cases move the first 1,024 (offset, size) pairs to the back, preserving
the values, row lengths and whole-child coverage. This puts the extreme offsets
inside the sequence, as can happen when views are out of order.
[Raw measurements and checks](../raw-results/arrow-rs-sort-sliced/follow-up/mixed-endpoints/)

@@ENDPOINTS@@

The ordinary shuffled input was slower in five of ten pairs (+1.1% at the
median), consistent with avoiding most of the scan. With the rows rotated and
a limit of one, **all ten pairs were slower**. The median penalty was **25.6%**
and the smallest was 13.1%. The simulator counted about 1,536 extra conditional
branch misses per sort. Without the limit the rotated shuffled case was slower
in nine pairs (+4.1%). Small changes remain uncertain given host variation.

The experiment passed the `arrow-ord` package tests and Clippy checks. It is
retained as evidence only. An early exit helps views with favorable row order
but does not address the general problem. The [narrower patch](arrow-rs-sort-sliced-list-only.md)
avoids this path entirely.

### Combining the selection hint with a full-span check

The [fourth experiment](../../investigations/arrow-rs-sort-sliced/final/combined.diff)
compares against the unmodified sort kernel on `aa1980e4`. It borrows the full
child when possible, skips the bounds scan for an empty child, and uses
`select_unpredictable` to keep empty rows out of both bounds. If a smaller
span is ranked, empty rows use the first offset before rebasing. The code
leaves the choice of machine instructions to the compiler.

The [extended test](../../investigations/arrow-rs-sort-sliced/final/combined-harness.diff)
keeps the earlier thirteen inputs and adds five. One asks for a single row with
the child already in order. The three `padded` cases leave a single unused value
on each end of the child. Empty rows can point to zero or the end of the child,
outside the ranked interval. The `wide` case leaves 16,384 unused values on each
side of 2,048 singletons. As before, 64 inputs per case are checked for identical
indices. Each comparison uses ten paired rounds and 21 batches per process.
[Raw data and checks](../raw-results/arrow-rs-sort-sliced/follow-up/mixed-combined/)

@@COMBINED@@

The shuffled and rotated inputs no longer showed a consistent large penalty.
The rotated case with a limit of one had a median change of −1.4%, with four
pairs slower. The number of simulated conditional misses increased by about four
per sort there. The alternating limit case was slower in nine of ten pairs
(+5.6%). Timing variation limits the precision of these smaller comparisons.

The two all-empty inputs tell different stories. With a zero-length child,
the scan is skipped. Instructions fell by 16.60% and paired time fell by 17.2%.
With a two-element child, the same empty rows require a scan and rebasing even
though the ranked span is empty. Instructions rose by 15.61% and **all ten
pairs were slower**. Median time rose by **42.5%** (14.66 to 20.06 µs by
column medians). At the other extreme, ranking 2,048 instead of 34,816 values
in `wide-shuffled` cut paired time by **85.2%**. All ten pairs improved.
This comparison isolates a cost on small children even after reducing misses.

The [verification archive](../raw-results/arrow-rs-sort-sliced/follow-up/mixed-combined/checks.zip)
includes 278 unit and seven documentation test passes for `arrow-ord`, formatting,
spelling, Clippy and a Rust 1.88 library check. The older compiler reported one
existing unknown lint in `arrow-ipc`. The same 400,000 generated arrays produced
identical index buffers on both sides. The intentionally wrong sort options
produced 7,268 mismatches in 20,000 control arrays. The full workspace results
in the [contribution report](../../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md)
apply to the two proposed patch pairs. The combined experiment had package tests.

### Using the row count to decide whether to scan

The [row-count experiment](../../investigations/arrow-rs-sort-sliced/final/bound.diff)
applies one change on top of the combined variant. If the child is no longer than
the view, it ranks the original child without scanning offsets or constructing a
slice. On a longer child it uses the combined algorithm. This caps the number of
child values ranked on the direct path at the number of rows. The count alone
cannot predict the cost of ranking, which depends on the child type and order.

The baseline is again the benchmark commit with unmodified sort code. The
[extended harness](../../investigations/arrow-rs-sort-sliced/final/bound-harness.diff)
retains all 18 earlier inputs and adds seven around the decision point. The views
always have 4,096 rows.

| New input | What changes |
|---|---|
| `equal-shuffled` and `above-shuffled` | The same 2,048 singletons start at child offset 1,024. Adding one unused value at the end changes the child length from 4,096 to 4,097. |
| `equal-empty` and `above-empty` | All rows are empty. The child has 4,096 or 4,097 random Int64 values. Both extremes of the child occur as empty offsets. |
| `above-empty-bool` | Same all-empty view over 4,097 Boolean values. |
| `cover-sorted-limit1` and `cover-bool-limit1` | Shuffled empty rows and two-element rows, with one three-element row. All 4,097 child values are used. Each call selects one row. The child holds presorted Int64 or pseudorandom Boolean values. |

[Timing, simulation and checks](../raw-results/arrow-rs-sort-sliced/follow-up/mixed-bound/)

@@BOUND@@

For the two unused child values in `padded-empty` the direct path helped in
all ten pairs. Median paired time fell **18.7%** against the original kernel.
The larger `wide-shuffled` case retained an **85.6%** reduction. The shuffled
singleton case split evenly between faster and slower pairs. The range with
a limit of one was particularly wide, from −39.9% to +87.2%.

The cutoff can miss substantial savings. At exactly 4,096 random Int64 values
the kernel still ranked the entire child for an all-empty view (median paired
change −1.5%). Adding one unused value triggered the scan. It found an empty
span and the median time fell **85.2%** against that input's baseline. All ten
pairs improved. The output indices were identical across the two inputs.

Conversely, the two `cover` cases use all 4,097 values, so the scan saves no
ranking work. With a limit of one, the presorted Int64 case was slower in
eight pairs (**+15.9%** at the median) and the Boolean case was slower in
nine (**+17.8%**). Both median changes remained positive when grouping the
five pairs with the baseline first and the five with the experiment first.
Both full ranges include improvements. The scan also added 4.46% and 5.33%
to instruction counts respectively. This is evidence of a cost on these
inputs. A child length cutoff alone gives no assurance that a scan pays off.

The [verification logs](../raw-results/arrow-rs-sort-sliced/follow-up/mixed-bound/checks.zip)
cover the package tests (278 unit and seven documentation tests), Clippy for
the kernel and timing harness, formatting and spelling. Rust 1.88 passed
with the same unknown lint in `arrow-ipc`. The experiment and baseline
returned identical indices on the same 400,000 generated arrays. The negative
control detected 7,268 mismatches. For both `shuffled` and `empty` the index
buffers matched across the threshold as well as between builds. The broader
workspace and two-profile results for the recommended List pair remain separate.

## 4. Counts for ordinary inputs

The [pinned repeat](../raw-results/arrow-rs-sort-sliced/follow-up/) and
[newer repeat](../raw-results/arrow-rs-sort-sliced/follow-up/current-counts/)
matched all 33 original allocation rows on both sides, including the `minify` cases.
For the single random-length Int64 List slice with no nulls, requested bytes fell
from 21,139,088 to 461,860. This measures total requested bytes, not peak memory.

These instruction counts are per sort with one fixed input. The main cases have
4,096 rows. `i64` uses lengths 0–8, `sorted1` one presorted value and `bool1` one
Boolean per row. A trailing number gives the row count for a tiny input.
The harness subtracts setup from 50 calls for large inputs or 1,000 for tiny ones.

### Original pin

@@COUNTS@@

### Newer pin

@@CURRENT_COUNTS@@

On both builds the cost for random Int64 inputs was roughly 0.26% for List
and 0.61% for ListView. A single-row ListView cost 22–23% more instructions.
[The original report](arrow-rs-sort-sliced.md#3-executed-instructions) also covers
one codegen unit. Counts vary with compiler, executable and input.

### Combined experiment on the newer pin

@@COMBINED_COUNTS@@

At 4,096 rows the combined approach added 0.30% to the random Int64 ListView
instruction count and 4.17% to the presorted singleton case. The one-row view
added 3.57%. These are default-profile instruction counts. The
[allocation probe](../raw-results/arrow-rs-sort-sliced/follow-up/mixed-combined/counts/)
matched the original baseline on 17 full-span cases. On the other 16 the requested
bytes and call counts matched version 4. This experiment has no separate
one-codegen-unit or Criterion result.

### Row-count experiment on the newer pin

@@BOUND_COUNTS@@

The [allocation measurements](../raw-results/arrow-rs-sort-sliced/follow-up/mixed-bound/counts/)
matched the previous experiment on all 33 cases. Both 4,096-row singleton
controls take the direct path. The presorted Int64 view used 9.47% fewer
instructions than the original kernel. The Boolean view used 5.29% fewer.
Those figures include the change from buffer accessors to plain slices
in version 4. On random variable-length rows where the child is larger,
the view used 0.30% more instructions. The one-row view added 29 instructions
(+1.72%). These are comparisons to the tested baseline in the default profile.
They do not isolate the effect of the threshold by itself.

## 5. Reproducing the problem in Arrow 60.2.0

The [standalone reproducer](../../pull-requests/arrow-rs-sort-sliced/reproducer/)
sorts a whole fixed-length List, then sorts its 32 slices separately. The 32
results are separate permutations. This illustrates the cost of repeated child
ranking in the released crate. It is not a before/after test of the patch.

| Run | Whole array | 32 slices |
|---|---:|---:|
@@MRE@@

## 6. Measurement limits

All timed runs used CPU 3 with builds, other tests and simulations finished.
[The canary](../scripts/canary/canary.c) executes fixed arithmetic and
random reads over 256 MiB. These short checks bookend the series. They cannot
detect every fluctuation during it. Keep the full ranges, particularly for
differences of a few percent. No outliers or rounds were discarded.

December 27, before and after the main series

@@CANARY@@

December 28, before and after the separate endpoint comparison

@@ENDPOINT_CANARY@@

The endpoint run's slowest pre-run random-read probe took 278.7 ms against a
77.2 ms median. The selected CPU was not isolated from other tenants. The
direction of the larger effects across pairs carries more weight here than
small changes in the medians.

December 28, before and after the separate combined experiment

@@COMBINED_CANARY@@

The arithmetic median rose from 386.40 to 463.25 ms and the random-read median
rose from 101.65 to 128.05 ms. These readings limit comparisons across time.
Each row uses adjacent baseline and candidate processes with alternating order.
The combined experiment ran after the cloud workspace resumed. The reported
CPU model, kernel, toolchain and CPU affinity matched the earlier configuration.
Its baseline and candidate ran in the same session. Do not compare absolute
times across sessions.

December 28, before and after the separate row-count comparison

@@BOUND_CANARY@@

The arithmetic median rose from 411.85 to 504.40 ms. The random-read median
rose from 110.70 to 173.05 ms. Variation on this host makes the exact sizes
of small effects uncertain. The comparison uses every round, including the
slowest observations.

## 7. Repeat the work

To verify the archived data without Rust, from `oss-engineering/` run

```bash
python3 benchmarks/scripts/follow_up.py --check
python3 benchmarks/scripts/rounds.py benchmarks/raw-results/arrow-rs-sort-sliced/follow-up/criterion.zip
```

For fresh measurements, use the [worktree instructions](../../repositories/pins.md)
once with `variant=v4-original` and once with `variant=v4`. Continue with `work` and `oss` set. Use a new output directory
and choose a CPU in your process's allowed set. The following commands assume Linux
with Python 3.10+, Git, Rustup, Valgrind, GCC and `taskset`.

```bash
cd "$oss"
H=investigations/arrow-rs-sort-sliced/final
out=$(mktemp -d)
cpu=3
gcc -O2 benchmarks/scripts/canary/canary.c -o "$out/canary"
sh "$H/harness/build.sh" "$work/base" "$work/cand" "$out/build"
sh "$H/harness/measure.sh" "$out/build" "$out/counts" 0
python3 "$H/mixed.py" count "$out/build" "$out/mixed"
python3 "$H/mixed.py" time "$out/build" "$out/mixed" --rounds 10 --cpu "$cpu"
```

For the conditional and hint experiments, start from the original pin's version 4
checkout. Use `conditional` for one run and `select` for the other. Each experiment
applies just one diff. Reuse the already measured version 4 binary for its baseline.

```bash
name=select
git -C "$work/cand" worktree add --detach "$work/$name" HEAD
git -C "$work/$name" apply --index "$oss/$H/$name.diff"
git -C "$work/$name" commit -qm "Local mixed-row experiment"
sh "$H/harness/build.sh" "$work/cand" "$work/$name" "$out/$name-build"
mkdir "$out/$name-pair"
cp "$out/build/cand.commit" "$out/$name-pair/base.commit"
cp "$out/$name-build/cand.commit" "$out/$name-pair/cand.commit"
ln -s "$out/build/target-cand" "$out/$name-pair/target-base"
ln -s "$out/$name-build/target-cand" "$out/$name-pair/target-cand"
python3 "$H/mixed.py" count "$out/$name-pair" "$out/$name-results"
python3 "$H/mixed.py" time "$out/$name-pair" "$out/$name-results" --rounds 10 --cpu "$cpu"
```

For the endpoint comparison use the newer revision's `variant=v4` worktrees,
with `H`, `out` and `cpu` set as above. Create a separate copy of the harness so
the original mixed-row executables can be reproduced.

```bash
git -C "$work/cand" worktree add --detach "$work/ends" HEAD
git -C "$work/ends" apply --index "$oss/$H/endpoints.diff"
git -C "$work/ends" commit -qm "Local experiment with ListView bounds"
mkdir "$out/ends"
cp -r "$H/harness" "$H/mixed.py" "$out/ends/"
(cd "$out/ends" && git apply "$oss/$H/rotated-harness.diff")
sh "$out/ends/harness/build.sh" "$work/base" "$work/ends" "$out/ends/build"
python3 "$out/ends/mixed.py" count "$out/ends/build" "$out/ends/mixed"
python3 "$out/ends/mixed.py" time "$out/ends/build" "$out/ends/mixed" --rounds 10 --cpu "$cpu"
```

For the combined comparison, start from the clean version 4 worktree.
The combined harness already includes the rotated cases. Apply its diff to the
original harness. Finish all checks and builds before measuring native times.

```bash
git -C "$work/cand" worktree add --detach "$work/combined" HEAD
git -C "$work/combined" apply --index "$oss/$H/combined.diff"
git -C "$work/combined" commit -qm "Local experiment with selection and full-span ranking"
git -C "$work/combined" submodule update --init
mkdir "$out/combined"
cp -r "$H/harness" "$H/mixed.py" "$out/combined/"
(cd "$out/combined" && git apply "$oss/$H/combined-harness.diff")
trial="$out/combined"
sh "$trial/harness/build.sh" "$work/base" "$work/combined" "$trial/build"
python3 "$trial/mixed.py" count "$trial/build" "$trial/mixed"
sh "$trial/harness/measure.sh" "$trial/build" "$trial/counts" 0 50
sh reviews/arrow-rs-sort-sliced/harness/correctness-fuzzer/compare.sh \
    "$work/base" "$work/combined" "$trial/oracle" 400000
taskset -c "$cpu" "$out/canary" 20 > "$trial/mixed/canary-before.tsv"
python3 "$trial/mixed.py" time "$trial/build" "$trial/mixed" --rounds 10 --cpu "$cpu"
taskset -c "$cpu" "$out/canary" 20 > "$trial/mixed/canary-after.tsv"
```

For the row-count experiment, start with the previous combined worktree and
harness. Keep the baseline unchanged. Use a new output directory so that the
two experiments cannot share result files.

```bash
git -C "$work/combined" worktree add --detach "$work/bound" HEAD
git -C "$work/bound" apply --index "$oss/$H/bound.diff"
git -C "$work/bound" commit -qm "Local experiment with a ListView row-count check"
git -C "$work/bound" submodule update --init
trial="$out/bound"
mkdir "$trial"
cp -r "$out/combined/harness" "$out/combined/mixed.py" "$trial/"
(cd "$trial" && git apply "$oss/$H/bound-harness.diff")
sh "$trial/harness/build.sh" "$work/base" "$work/bound" "$trial/build"
python3 "$trial/mixed.py" count "$trial/build" "$trial/mixed"
sh "$trial/harness/measure.sh" "$trial/build" "$trial/counts" 0 50
sh reviews/arrow-rs-sort-sliced/harness/correctness-fuzzer/compare.sh \
    "$work/base" "$work/bound" "$trial/oracle" 400000
taskset -c "$cpu" "$out/canary" 20 > "$trial/mixed/canary-before.tsv"
python3 "$trial/mixed.py" time "$trial/build" "$trial/mixed" --rounds 10 --cpu "$cpu"
taskset -c "$cpu" "$out/canary" 20 > "$trial/mixed/canary-after.tsv"
```

For the newer pin's Criterion run and the standalone reproducer, from `oss-engineering/`

```bash
taskset -c "$cpu" python3 benchmarks/scripts/interleaved.py \
    --base-dir "$work/base" --cand-dir "$work/cand" --bench sort_kernel \
    --filter list --rounds 10 --out "$out/criterion"
R=pull-requests/arrow-rs-sort-sliced/reproducer
cargo +1.100.1 build --locked --release --manifest-path "$R/Cargo.toml"
for i in 1 2 3 4 5; do taskset -c "$cpu" "$R/target/release/sort-sliced-list-repro"; done
```

The canary command before and after each series was `taskset -c 3 "$out/canary" 20`.
For comparable results finish all builds before collecting timings.

Generated from [this template](arrow-rs-sort-sliced-follow-up.template.md) with
[follow_up.py](../scripts/follow_up.py).
