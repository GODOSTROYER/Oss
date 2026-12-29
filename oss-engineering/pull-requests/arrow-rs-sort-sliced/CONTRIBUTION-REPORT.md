# Arrow Rust contribution report

**Ready for owner review.** Review the [List and LargeList pair](../../implementation/arrow-rs-sort-sliced/list-only/)
first. Hold the broader patch because it slows some unsliced ListViews. No issue, fork push, pull request or
merge is recorded. The [project status](../../STATUS.md) covers the wider programme.

## What goes wrong

[`sort_to_indices`](https://github.com/apache/arrow-rs/blob/aa1980e4f29f03b730d1448a38985508e10cfe28/arrow-ord/src/sort.rs#L564-L605)
ranks a List's entire child array before comparing rows. A slice can share the whole
parent child array. Sorting 4,096 four-element lists sliced from 262,144 lists
therefore ranks **1,048,576 values when the slice needs 16,384**. Sorting successive
batches repeats that work. A small positive limit still ranks the child.

The [standalone reproducer](reproducer/) demonstrates this on **Arrow 60.2.0 and
60.3.0**. On 60.3.0, the parent took 65.7–125.8 ms over five runs. Sorting
the same rows as 32 separate batches took 1.17–1.36 seconds in total. These calls
return different groups of indices. The patch measurements below compare the same
workload on two builds.

The [downstream investigation](../../investigations/arrow-rs-sort-sliced/downstream/REPORT.md)
traced a path through DataFusion 56 for single list keys over large batches.
We do not know how often applications use this path. An improvement in query
runtime cannot be inferred from the Arrow kernel alone.

## List and LargeList results

On the narrower patch, **all 20 paired sorts of sliced Lists were faster**.
Variable-length rows with nulls took 0.480 ms instead of 32.00 ms. Rows with
four elements took 0.566 ms instead of 38.50 ms. Those times are medians
of ten process medians. Changes below use the median paired ratio, with the
smallest and largest changes in parentheses. Times in the table are microseconds.

| Criterion case | Baseline µs | Proposed µs | Change (range) | Slower pairs |
|---|---:|---:|---:|---:|
| `sort sliced list<i64>[0-8] nulls to indices 2^12` | 32,000.10 | 479.57 | -98.4% (-98.6% to -98.3%) | 0/10 |
| `sort list<i64>[0-8] nulls to indices 2^12` | 475.27 | 486.50 | +2.2% (-7.2% to +11.8%) | 7/10 |
| `sort sliced list<i64>[4] to indices 2^12` | 38,495.83 | 565.77 | -98.5% (-98.8% to -98.3%) | 0/10 |
| `sort list<i64>[4] to indices 2^12` | 544.01 | 552.83 | 0.0% (-5.1% to +12.6%) | 5/10 |

The compact cases contain the same 4,096 rows after removing unused child data.
Their timing ranges cross zero. These Criterion cases use List with i32 offsets.
LargeList shares the implementation and has separate correctness and allocation checks.

- **Bytes requested.** For one random-length Int64 slice without nulls, both List
  and LargeList fell from 21,139,088 to 461,860 bytes (−97.82%). This required
  seven allocation calls instead of six. Over 128 consecutive List slices the
  total fell from 2,697,414,656 to 29,418,072 bytes. These are cumulative requests.
  Peak memory was not measured.
- **Full arrays.** The narrower patch borrows the original child when the offsets
  already cover it. A compact control kept its original 461,748 bytes in six calls.
  The five 4,096-row List controls added 21 or 22 instructions per sort in the
  default build. With one codegen unit the presorted singleton case used 2.63%
  more instructions, and random Int64 used 0.17% more.
- **Limits.** On tiny one-row Lists, eight of ten pairs were slower (median
  +3.3%). Every full and tiny List range included changes in both directions.
  Unchanged ListView code also showed variation. Values hidden under null
  rows inside a slice can still be ranked. This pair leaves `sort_list_view`,
  FixedSizeList and dictionaries unchanged.
  Sliced ListViews still incur the original cost.

The [full comparison](../../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md)
includes both build profiles, ten other List timing cases and nine ListView controls.
Timings use paired ratios. The two [x86-64 VMs](../../benchmarks/environment/environment.md)
are shared. We kept every paired round and recorded timing variation.

## Why hold the original four-type patch

Version 4 reduced median paired time by **98.4–98.8%** in the four original sliced
cases. The repeat on newer Arrow main showed **98.4–98.5%** reductions and every one
of its 40 sliced pairs improved. A different input exposed the trade-off.

On compact ListViews, 2,048 empty rows were shuffled among 2,048 singletons. The
baseline and patch ranked exactly the same 2,048 child values. Median time rose
**26.0%** at `11f2fdb6` and **24.7%** at `aa1980e4`. Every one of those 20 pairs
was slower. On the newer build a limit of one raised the penalty to **55.7%**.
Alternating the empty and singleton rows gave +0.6% without a limit. Instruction
counts alone missed the cost. Simulated conditional branch misses increased
by about one per row. Hardware counters were unavailable.

The [follow-up experiments](../../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md#3-alternatives-for-empty-listview-rows)
tested alternative implementations. A selection hint sped up shuffled rows relative
to version 4 but slowed all-empty rows by 67.5%. A third approach checked
the ends of the sequence first. When the same rows were rotated out of order,
a limit of one still cost 25.6% more than upstream. All ten pairs were slower.

Combining selection with direct ranking of a fully covered child removed the
consistent slowdown on shuffled rows. A smaller child exposed another cost.
For 4,096 empty rows with two unused child values, time rose 42.5% at the
median, with all ten pairs slower. When 32,768 child elements lay outside the
span of 2,048 singletons, the same code reduced paired time by 85.2%.

A fifth experiment skipped the scan when the child had at most one value per
row on average. Compared with upstream, the two-value case improved by 18.7%
and the wide case by 85.6%. But when all 4,097 values were used by 4,096
rows, a limit of one cost 15.9% more for presorted integers and 17.8% more
for Booleans. Both timing ranges crossed zero. These measurements support
keeping ListView separate until the cost of scanning is better understood.

## Review package

| Material | List and LargeList | Version 4 including both ListView types |
|---|---|---|
| Source | [Benchmark](../../implementation/arrow-rs-sort-sliced/list-only/0001-bench.diff) and [fix](../../implementation/arrow-rs-sort-sliced/list-only/0002-fix.diff) | [Benchmark](../../implementation/arrow-rs-sort-sliced/0001-bench.diff) and [fix](../../implementation/arrow-rs-sort-sliced/0002-fix.diff) |
| Explanation | [Code and checks](../../implementation/arrow-rs-sort-sliced/list-only/) | [Technical briefing](../../learning/arrow-rs-sort-sliced-briefing.md) |
| Correctness | [Verification and logs](../../reviews/arrow-rs-sort-sliced/round2/list-only.md) | [Verification and logs](../../reviews/arrow-rs-sort-sliced/round2/verification.md) |
| Performance | [Four benchmarks and controls](../../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md) | [Original results](../../benchmarks/candidate/arrow-rs-sort-sliced.md) and [repeats](../../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md) |
| Drafts | [Issue and PR](list-only-draft.md) | [Issue](issue-draft.md) and [PR](pr-description-draft.md) |

Choose one pair and apply its benchmark first in a clean checkout. The
[pins](../../repositories/pins.md) record the source revisions and tested Git
tree IDs. Both pairs edit the same files and must be used independently.

## Correctness and readiness

A valid List has nondecreasing offsets. Every row lies between the first and
last offsets. Subtracting the first offset from both bounds indexes the same
values in a sliced child. Removing values outside the range changes some
numerical ranks while preserving every order and equality comparison among
retained values. The outer sort still controls null rows, direction and limits.
Tie order remains unspecified. The [six-row example](../../learning/arrow-rs-sort-sliced-briefing.md#trace-the-six-row-test)
shows how the offset ranges and null ordering work, with runnable checks for
both offset widths.

- **Both pairs** passed 8,912 workspace tests each, with 34 ignored and zero
  failures on `aa1980e4`. Each candidate produced the same output indices as its
  baseline across 400,000 generated arrays. Each run included 200,000 List
  and LargeList inputs and 200,000 ListView and LargeListView inputs. The
  latter are unchanged controls for the List-only patch. Both runs used
  the same seeds.
- **List and LargeList** passed format, lint and spelling checks and built on
  both WebAssembly targets. Rust 1.88 checked both libraries with one warning
  in unchanged `arrow-ipc` code. Six deliberate correctness errors were caught.
  The test also passed on the old code, so performance needs its own checks.
- The [document review](../../reviews/arrow-rs-sort-sliced/round2/documents.md)
  documents **7/7 local evidence stages**. That score measures completeness.
  Version 4 fails the stated goal on unsliced inputs. The earlier
  [independent AI reviews](../../reviews/arrow-rs-sort-sliced/SUMMARY.md)
  concern the broader change. Human review and fork CI are still pending.

## Owner decisions

1. Review the chosen patch line by line and rerun its checks. Confirm that you
   can explain the ordering argument, empty rows, null lists with hidden values,
   positive limits and measured costs on full arrays.
2. Refresh [ownership and duplicate checks](../../reviews/arrow-rs-sort-sliced/round2/documents.md#upstream-check).
   The December 27–28 searches found no matching fix. They cannot rule out work in progress.
3. If proceeding, follow the [submission plan](README.md). Use one scope for the
   issue and pull request. Rewrite the text, use your own measurements, disclose
   AI assistance, enable CI in your fork and answer review personally.

The dictionary work needs a new threshold study after the List change merges.
Calcite waits until Arrow is in review. See the [contribution log](../../portfolio/contribution-log.md)
and [decisions](../../DECISIONS.md) for later work.
