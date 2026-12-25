# Why small repeated-input timings are not used as evidence

Private working note. Written 2026-12-25 while measuring version 3 of the fix.

## What was seen

The first full harness run of version 3 sorted every case in one process, each case on one
fixed input. One case stood out, in all six alternating rounds:

| Case (4,096 rows, not sliced) | Baseline | Version 3 | Ratio per round |
|---|---|---|---|
| `List<bool>[1]` | 47.3 us | 101.1 us | 2.09 (1.70 to 2.69) |
| `ListView<bool>[1]` | 48.8 us | 105.0 us | 2.16 (1.63 to 2.72) |

Raw data: `../../../benchmarks/raw-results/arrow-rs-sort-sliced/superseded/fix-v3/harness/`.

The same two binaries gave about 49 us each when the case ran alone in a fresh process. The
same shape at 262,144 rows was at parity (3.45 ms and 3.40 ms). The instruction count for the
case differed by 4% (593,820 and 618,705 per call). So the factor of two was not more work.

## What it is

1. **Not page faults.** `perf stat -e page-faults` over the whole run: 62,027 (baseline) and
   61,290 (version 3).
2. **The time is inside the standard library's sort.** `perf record -e cpu-clock`, restricted
   to the time window of the case: `core::slice::sort::unstable::quicksort` takes 77% of the
   baseline's 48 us and 90% of version 3's 83 us. That function is not touched by the change.
3. **Sorting the same small input again and again is learned by the branch predictor.**
   `repeat-model/` is a stand-alone program with no Arrow code: 4,096 rows, two distinct rank
   values, the same `(row, &rank[row..row + 1])` layout and comparator as `sort_list`. Time per
   row, median of 21 samples:

   | Rows | 1 input | 2 | 4 | 16 | 64 | 256 inputs in rotation |
   |---|---|---|---|---|---|---|
   | 1,024 | 4.80 ns | 5.52 | 5.04 | 9.80 | 11.85 | 11.97 |
   | 4,096 | 4.86 ns | 6.13 | 8.32 | 10.87 | 12.13 | 12.21 |
   | 16,384 | 12.62 ns | 13.58 | 8.85 | 12.55 | 11.79 | 11.76 |
   | 65,536 | 9.27 ns | 12.23 | 10.96 | 12.80 | 12.22 | 12.39 |

   One fixed 4,096-row input sorts 2.5 times faster than inputs the predictor has not seen.
   About 12 ns per row is the cost without that help, and it matches the 262,144-row harness
   case (13 ns per row).
4. **How much of that help a binary gets depends on things unrelated to the change.** Ten
   builds that differ by a few lines in `sort_list` / `sort_list_view`, same case, each run
   twice alone (median, us):

   | Build | `List<bool>[1]` | `ListView<bool>[1]` |
   |---|---|---|
   | baseline | 31.8, 45.1 | 33.4, 43.5 |
   | eight candidate variants | 48.2 to 50.6 | 52.8 to 57.3 |
   | one variant, one run | 81.4 | 88.4 |
   | version 3, one run | 50.6 | 101.1 (fastest sample 52.4) |

   The baseline lands between "fully learned" and "not learned"; the candidates mostly land
   at "not learned"; and there is a slower mode near 100 us that single runs fall into.
5. **The slow mode hits the baseline too.** With the harness changed to rotate through 64
   inputs (below), three fresh processes each:

   | Case | Baseline | Version 4 |
   |---|---|---|
   | `List<bool>[1]`, 64 inputs in rotation | 56.3, 51.3, 56.2 | 56.9, 56.4, 56.3 |
   | `ListView<bool>[1]`, 64 inputs in rotation | 95.5, 95.5, 95.1 | 58.7, 60.7, 48.0 |
   | `List<bool>[1]`, one input repeated | 37.6, 41.8, 42.3 | 49.2, 43.8, 49.2 |
   | `ListView<bool>[1]`, one input repeated | 39.1, 46.3, 45.4 | 52.4, 47.5, 49.8 |

   Here the baseline is the one at 95 us, in every process, and the candidate is not.

`placement-model/` moves one buffer relative to the other in 16-byte steps with rotating
inputs. One placement of 256 was 1.5 to 1.7 times slower in both sweeps (`sweep1.tsv`,
`sweep2.tsv`); the rest were flat. So placement can matter, but this model does not reproduce
the 100 us mode, and its cause is **not identified**. What is established is that it is in
unchanged code, that it is not extra instructions, and that it can fall on either build.

## What changed because of it

- The timing harness (`../final/harness/src/bin/timing.rs`) now sorts 64 different inputs of
  the same shape in rotation for every case of 4,096 rows or fewer, and keeps a "one input
  repeated" copy of the 4,096-row cases for comparison. The slices compared with `minify` are
  64 different slices.
- Every case runs in its own process (`measure.sh`), baseline and candidate back to back, so
  no case inherits another's heap or predictor state.
- Claims about cost on inputs that are not sliced rest on instruction counts, which do not
  have this problem. Wall-clock figures for small inputs are reported with their ranges and
  are not used to claim a difference of a few percent in either direction.
- The repository's own criterion benchmarks sort one fixed 2^12-row input, like every other
  benchmark in `sort_kernel.rs`. The eight new ones do the same, to stay consistent with the
  file. Their sliced cases differ by a factor of about 90, which no predictor effect
  explains; their unsliced controls are subject to the effect described here and are reported
  with ranges.

## Limits

- One machine (virtual, 4 cores, no hardware counters), so mispredictions were not counted
  directly. The explanation in point 3 rests on the model program and on the instruction
  counts, not on a misprediction counter.
- The tables in points 4 and 5 are single runs taken while nothing else was running, copied
  from the session; they are not stored as raw files.
- The machine was restarted between point 2 and point 4. Same CPU model and cache sizes
  (`../../../benchmarks/environment/environment.md`).
