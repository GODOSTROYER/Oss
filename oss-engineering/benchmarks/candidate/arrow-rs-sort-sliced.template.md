# Benchmarks: sorting sliced List and ListView arrays in arrow-rs

Private working document. Generated from `arrow-rs-sort-sliced.template.md` by
`../scripts/fill_report.py`; the tables are produced from the raw data, not typed by hand.

- Baseline: `@@BASE_COMMIT@@`, upstream main `11f2fdb6` plus the benchmark commit only.
- Candidate: `@@CAND_COMMIT@@`, the baseline plus the fix.
- Both built with the repository's pinned toolchain (Rust 1.100.1), release profile, default flags.
- Machine: `../environment/environment.md`. 4 virtual x86-64 cores, no hardware counters.
  Measured on 2026-12-25 between @@STARTED@@ and @@FINISHED@@ UTC with nothing else running.
  The load average recorded before each run was between @@LOAD_MIN@@ and @@LOAD_MAX@@
  (one benchmark process is a load of 1).
- Raw data: `../raw-results/arrow-rs-sort-sliced/`. Earlier runs of earlier versions of the fix
  are under `superseded/` there and are not used below.

Wall-clock times come from one virtual machine and should be read as "this is what this
machine did". Bytes requested and instructions executed do not depend on the machine's load
and are the firmer evidence.

## 1. The eight criterion benchmarks

Command, run alternately for baseline and candidate, ten rounds, swapping which side goes first
each round (`../scripts/interleaved.py`):

```bash
cargo bench -p arrow --bench sort_kernel --features test_utils -- --noplot list
```

`list` also selects the eight list benchmarks that existed before; they sort arrays that are not
sliced and are in the table for that reason.

Baseline and Proposed are the median over the ten rounds of criterion's median estimate.
Change is the median of the ten per-round ratios (the two runs of a round are next to each
other in time). Variability is the smallest and largest per-round change.

@@CRITERION_PR_TABLE@@

The same data with the range of each side and a rough bootstrap interval for the median ratio
(`../scripts/rounds.py`, 10,000 resamples of the ten rounds, fixed seed):

@@CRITERION_INTERVALS@@

Reading it:

@@CRITERION_READING@@

## 2. Bytes requested from the allocator in one call

A counting global allocator around one `sort_to_indices` call
(`../../investigations/arrow-rs-sort-sliced/final/harness/src/bin/alloc.rs`). Deterministic.

@@ALLOC_TABLE@@

## 3. Instructions executed per call

`valgrind --tool=cachegrind --cache-sim=no`, 4,096 rows, 50 calls after building the input, minus
the count with 0 calls, divided by 50 (`.../final/harness/measure.sh`, `src/bin/count.rs`).
Deterministic. None of these arrays is sliced, so this is the cost the change adds where it
cannot help.

@@INSTR_TABLE@@

For lists the extra work is two subtractions per row. For list views it is one pass over
offsets and sizes, plus the empty-row check and one subtraction per row.

Very small arrays show the fixed cost per call, which is the new `slice` of the child
(1,000 calls, same method):

@@TINY_INSTR_TABLE@@

How the form of the code was chosen. Same method and inputs, measured on earlier versions
(`../raw-results/arrow-rs-sort-sliced/superseded/variants-instructions.tsv` and
`../raw-results/arrow-rs-sort-sliced/variants-v4-instructions.tsv`):

@@VARIANT_TABLE@@

@@VARIANT_READING@@

## 4. Inputs where the change cannot help: wall-clock

Timing harness (`.../final/harness/src/bin/timing.rs`): for each case, 41 samples of about 20 ms
each after 300 ms of warm-up; the figure is the median sample. Every case runs in its own
process, baseline and candidate back to back, for @@HARNESS_ROUNDS@@ rounds, swapping the order each
round. The ratio is taken per round.

Small inputs are sorted in rotation (64 arrays of the same shape with different values, one per
call), because sorting one small array again and again is learned by the branch predictor and
how well it is learned depends on code placement, not on the change
(`../../investigations/arrow-rs-sort-sliced/predictor/README.md`). The wall-clock figures below
are context. The claim about cost on these inputs is section 3.

2^18 rows, one input:

@@HARNESS_BIG@@

2^12 rows, 64 inputs in rotation:

@@HARNESS_ROTATING@@

2^12 rows, one input repeated (what a criterion benchmark does):

@@HARNESS_REPEATED@@

Very small arrays (64 inputs in rotation) and a list view whose rows are spread over the whole
child, as `take` leaves them:

@@HARNESS_TINY@@

Reading it:

@@HARNESS_READING@@

## 5. Why not call `minify` first

`minify` (merged in #12184) returns a compact copy, so sorting its output never ranks hidden
values. Same harness, 64 different 2^12-row slices of a 2^18-row list in rotation:

@@MINIFY_TABLE@@

@@MINIFY_READING@@

## 6. The stand-alone reproducer

`../../pull-requests/arrow-rs-sort-sliced/reproducer/`, built against the released `arrow`
60.2.0 from crates.io, five runs on the quiet machine
(`../raw-results/arrow-rs-sort-sliced/reproducer-arrow-60.2.0.txt`):

@@MRE_TABLE@@

## 7. What gets slower, in one place

@@SLOWER_LIST@@

## 8. What was not measured

- Any machine other than this one; aarch64; real hardware counters.
- Children other than Int64, Boolean and Utf8 in the timing harness (the randomized
  correctness checks cover 16 child types, but they do not time anything).
- Arrays above 2^18 rows; children above 2^32 elements (ranking does not support those at all).
- Any downstream system. The DataFusion figures in
  `../../investigations/arrow-rs-sort-sliced/downstream/REPORT.md` come from a modified build on
  a shared machine and are indicative only; they are not part of the claim.

## 9. Reproduce

```bash
# two worktrees of apache/arrow-rs: benchmark commit, and benchmark commit + fix
# (see ../../repositories/pins.md)
python3 ../scripts/interleaved.py --base-dir <bench worktree> --cand-dir <fix worktree> \
    --bench sort_kernel --filter list --rounds 10 --out <results dir>
python3 ../scripts/pr_table.py <results dir>
python3 ../scripts/rounds.py <results dir>

H=../../investigations/arrow-rs-sort-sliced/final/harness
sh $H/build.sh <bench worktree> <fix worktree> <new build dir>
sh $H/measure.sh <new build dir> <output dir> 8
python3 ../scripts/harness_summary.py <output dir> --md
```
