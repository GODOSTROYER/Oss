# Reproduction and root cause: `sort_to_indices` on sliced List / ListView / Dictionary

Upstream apache/arrow-rs at `11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a`. Worktree
`/home/user/upstream/arrow-rs-wt/repro` (branch `repro`, sources unmodified).
Built with rustc 1.97.0 in release mode; upstream pins 1.100.1 in `rust-toolchain.toml`,
but the harness sits outside the worktree and uses the default toolchain.

The machine was shared. **Every wall time here is indicative only.** Byte and allocation
counts are deterministic: the harness runs each case twice and asserts equal counts.

## Result

Reproduced. Sorting one 8,192-row slice of a 1,048,576-row `List<Int64>` allocates
84,182,340 bytes, against 919,120 for the same rows rebuilt as a fresh array (91.6x).
The time was about 214 ms against 1 ms (indicative). FixedSizeList, Int64 and Utf8
controls do not scale with the parent.

Ranking only the visible span is safe, with one trap in the design note (see "Trap").

## Root cause (VERIFIED by reading, line numbers at the pinned commit)

- `arrow-ord/src/sort.rs:571` (`sort_list`), `:591` (`sort_list_view`) and `:550`
  (`sort_dictionary`) call `child_rank(array.values(), ..)`. `child_rank` (`:662`) calls `rank`.
- Slicing keeps the parent's child: `arrow-array/src/array/list_array.rs:415-422`,
  `list_view_array.rs:387-395` and `dictionary_array.rs:404-411` all do
  `values: self.values.clone()`.
- `rank` copies every valid child value with its index into a Vec and sorts it
  (`rank.rs:67-74` for primitives, `:78-89` for bytes, `:349-365`), then allocates one `u32` per child element (`:372`).
- `sort_fixed_size_list` (`sort.rs:613`) has the same call but is not affected, because
  `FixedSizeListArray::slice` slices its child (`fixed_size_list_array.rs:401`).
- `limit` does not help: the ranking runs before the limit is used.
- `lexsort_to_indices` with one column goes to `sort_to_indices` (`sort.rs:971-974`), so it
  is affected in the same way. With several columns it uses comparators and does not rank.

The byte counts match the code. For `List<Int64>` each call allocates 20 bytes per child
element of the parent (16-byte pair plus 4-byte rank) plus 32 bytes per visible row.

## Measurements (MEASURED: `harness/target/release/measure`, full output in `results/measure.md`)

Whole array sorted as k equal slices. Lists have 1 to 7 elements, mean 4. The dictionary
has N/2 values. Ascending, nulls_first, no limit. N = 262,144:

| type | bytes k=1 | k=8 | k=32 | k=128 | ms k=1 / 8 / 32 / 128 (indicative) |
|---|--:|--:|--:|--:|---|
| `List<Int64>` | 29,379,124 | 6.00x | 23.15x | 91.74x | 62 / 380 / 1706 / 7356 |
| `LargeList<Int64>` | 29,379,124 | 6.00x | 23.15x | 91.74x | 79 / 483 / 1587 / 5450 |
| `List<Utf8>` | 37,775,308 | 6.45x | 25.12x | 99.80x | 178 / 1149 / 4939 / 18939 |
| `ListView<Int64>` | 29,379,124 | 6.00x | 23.15x | 91.74x | 59 / 340 / 1383 / 5389 |
| `Dictionary<Int32,Utf8>` | 7,864,376 | 4.27x | 15.47x | 60.27x | 17 / 94 / 347 / 1426 |
| `FixedSizeList<Int64,4>` (control) | 29,360,184 | 1.00x | 1.00x | 1.00x | 58 / 38 / 33 / 30 |
| `Int64` (control) | 6,291,512 | 1.00x | 1.00x | 1.00x | 7.2 / 5.9 / 5.4 / 5.0 |
| `Utf8` (control) | 6,291,512 | 1.00x | 1.00x | 1.00x | 25 / 7.7 / 5.8 / 5.0 |

Allocation counts are 6 per call for the nested and dictionary types and 4 for Int64 and
Utf8, whatever the size: the calls get bigger, not more numerous. N = 65,536 gives the
same ratios to within 0.02.

One slice of 8,192 rows from the middle of a 1,048,576-row parent, against the same rows rebuilt:

| type | slice bytes | rebuilt bytes | ratio | slice / rebuilt ms (indicative) |
|---|--:|--:|--:|---|
| `List<Int64>`, `LargeList<Int64>` | 84,182,340 | 919,120 | 91.6 | 214 / 0.98, 223 / 0.99 |
| `List<Utf8>` | 117,750,396 | 1,181,888 | 99.6 | 1045 / 2.4 |
| `ListView<Int64>` | 84,182,340 | 919,120 | 91.6 | 198 / 0.86 |
| `Dictionary<Int32,Utf8>` | 14,811,192 | 358,572 | 41.3 | 61 / 0.61 |
| three controls | equal | equal | 1.0 | equal within 0.01 ms |

Slice and rebuilt array returned the same index vector in every case.

Variants (N = 65,536, k = 1 and 32): `lexsort_to_indices` with one column, descending with
nulls first and last, ascending with nulls last, and limit 10 all allocate exactly the
same bytes as the plain case for the affected types. These parents contain no nulls, so
`nulls_first` changes nothing here; `equiv` below covers nulls.

## Profile (MEASURED: `perf record -e cpu-clock -g`, 10 s, N = 262,144, k = 32)

Built with frame pointers. Full tables in `results/perf-list.txt` and `perf-dict.txt`.

| | `List<Int64>` | `Dictionary<Int32,Utf8>` |
|---|--:|--:|
| inside `rank` (inclusive) | 99.1% | 98.4% |
| quicksort and its callees inside `rank_impl` (inclusive) | 76.1% | 83.9% |
| `memcmp` (self) | not listed | 45.3% |
| `primitive_rank` self time (pair building, rank write-out) | 21.8% | n/a |

Everything outside `rank`, including the sort of the rows, is under 1% for List and
under 2% for Dictionary.

## Is ranking a sub-range equivalent? Yes.

**Rank semantics (VERIFIED).**
- Ties: equal values all get the highest of their ranks (`rank.rs:33-34`; code `:377-390`).
  A valid value's rank is therefore the number of ranked elements at or before it.
- Nulls: all nulls share one rank. With nulls first it is the null count and every valid
  rank is larger. With nulls last it is `len` and every valid rank is at most
  `valid.len()`, which is smaller when a null exists (`:367-372`). `boolean_rank`
  follows the same rule (`:431-456`).
- `rank_impl_by` (`:301-347`) is the same algorithm for byte views.

**Argument.** Let S be the visible span, containing every element a valid row references.
For x, y in S, `rank(x) < rank(y)`, `=` or `>` depends only on how x compares with y
(value order, or the null rule), not on what else is in the array. That needs a total
order and an equality that agrees with it. Integers, intervals and i256 use `Ord`/`==`;
floats use `total_cmp` and bit equality (`arrow-array/src/arithmetic.rs:305-311, 446-455`).
So removing elements outside S changes the numbers but not any pairwise result. Lists
are compared as `&[u32]` with `Ord::cmp` (`sort.rs:581`, `:603`), which uses only pairwise
element results and lengths, so every list comparison is unchanged.

- **Null children.** Same argument. If all nulls are outside S, the null rank is unused.
- **Descending.** `child_rank` always ranks ascending, with
  `nulls_first != descending` (`sort.rs:665-668`), and `sort_impl` reverses the whole
  comparison (`:640`). Both depend only on the options, not on the child.
- **Empty lists.** `rank[a..a]` is an empty slice, equal to any other empty list. See "Trap".
- **Null rows hiding ranges.** Null rows go to `null_indices` and never read `rank`. In a
  List their elements fall inside S; ranking extra elements is harmless.
- **ListView overlap, disorder, gaps.** Any range inside `[min, max)` works; order and
  overlap do not matter.
- **u32.** `primitive_rank` panics if the child has more than `u32::MAX` elements
  (`rank.rs:66`); the byte paths cast `idx as u32` (for example `bytes_rank`, `:82`, `:85`) and would wrap. A
  sub-range counts only visible elements, so it can only move an input from failing to
  working. INFERRED; I did not run an array that large.
- **Byte views.** The sampling in `has_high_byte_view_key_collision_rate` may choose a
  different path for a sub-range. The paths give the same ranks, so only speed can change.

**Stronger than the design note.** Tie order should not change either. The sort receives
the same rows in the same order and gets the same answer to every comparison, and I know
of no randomness in the standard library's unstable sort (UNVERIFIED in its source; not
installed here).

**Check (MEASURED).** `harness/target/release/equiv 60000`, unmodified upstream code.
Each random sliced list array is compared with the array a sub-range rank would see:
same rows, child cut to the span, offsets rebased. All 60,000 arrays under all four
option sets gave **identical index vectors**, ties included, and the order was right by
`make_comparator`. It covers Int64 with many ties, Float64 with NaNs and signed zeros,
Boolean, Utf8, inline and long Utf8View, child nulls at 0/20/100%, row nulls at
0/25/100%, limits, and zero-length slices. Among them: 14,368 arrays with null rows hiding
elements, and 4,581 with child nulls only outside the range. As a negative control, a copy
with the child cut one element off failed at once (within 2,000 arrays).

I found no input where a sub-range rank changes the result.

### Trap: empty ListView rows

The design note takes min and max over valid, **non-empty** rows and indexes with
`offset - min`. A valid empty row may have any in-bounds offset, below `min` or above
`max`. `offset - min` then underflows, or the empty range starts past the end of `rank`
and slicing panics. The random test produced 8,634 arrays of the first kind and 3,710 of
the second. The fix must give size-0 rows an empty slice without using their offset, and
needs a test for it. `sort_list` has no such problem, since its offsets are monotonic.

## When it was introduced (VERIFIED with `git log -S`, `git blame`, `git tag --contains`)

| path | commit | PR | first release tag |
|---|---|---|---|
| Dictionary: all values sorted per call | `04bd3952` (2022-09-10, primitive values), `2f360e1e` (2022-09-10, Utf8 values) | #2680, #2698 | 23.0.0 |
| List, LargeList: `child_rank(array.values())` | `a81da6c8` (2023-08-04, "Cleanup sort") | #4613 | 46.0.0 |
| ListView, LargeListView | `253c5419` (2026-02-05) | #9347 | 58.0.0 |

- For lists this was a change in scaling. In 45.0.0 `sort_list_inner` sorted
  `values.value(index)` per visible row, with a costly dynamic comparison each time.
- #4613 also introduced `child_rank`, now used by dictionaries too. `db5314c5` (#4747,
  47.0.0) made it call `rank` to fix list ties; the scaling stayed the same.
- The #4613 page (read through a page summary, so possibly incomplete) says list sorting
  should be faster with ranks but that there were no benchmarks for it. The summary
  reported no mention of sliced arrays.

## Other costs in arrow-ord that follow the parent

MEASURED with `harness/target/release/hazards` (`results/hazards.md`): 8,192-row slice of
a 1,048,576-row parent against the same rows rebuilt. Times indicative.

| path | bytes slice / rebuilt | ms slice / rebuilt | cause |
|---|--:|--:|---|
| `sort_to_indices(REE<List<Int64>>)` | 42,165,288 / 524,168 | 93 / 0.46 | `sort_run_inner` slices the run values (`sort.rs:792`) and sorts them (`:795`), reaching `sort_list`. Fixed by the same change. |
| `cmp::eq(REE, REE)` | 8,389,688 / 66,616 | 0.49 / 0.024 | `run_ends_as_usize` (`cmp.rs:961-967`) copies all the parent's run ends, once per side (`:691-692`) |
| `cmp::lt(REE, scalar)` | 66,672 / 1,648 | 0.37 / 0.031 | compares every parent run value (`cmp.rs:981`, `:644-647`), then expands the visible ones |
| `cmp::lt(Dictionary, scalar)` | 66,776 / 2,256 | 1.6 / 0.025 | compares every dictionary value, then `take_bits` (`cmp.rs:494-495`). A good trade for small dictionaries |

Not affected by bytes: `partition` on List, Dictionary and REE, `cmp::eq(Dictionary,
Dictionary)`, and `sort`/`sort_to_indices` on `REE<Int64>`. `partition(REE)` and the
dictionary cases showed 1.8x to 2.8x longer indicative times; I did not investigate why.

## Minimal reproduction

`harness/src/bin/mre.rs` (30 lines, public API only). One run, indicative:

```
whole array, 1 call: 67.232589ms
same rows, 32 slices: 1.364832337s
```

## Reproduce

```
cd /home/user/Oss/oss-engineering/investigations/arrow-rs-sort-sliced/repro/harness
CARGO_BUILD_JOBS=2 cargo build --release
./target/release/measure        # about 5.5 minutes
./target/release/equiv 60000
./target/release/hazards
./target/release/mre
```

## Limits

- Only random values were measured. Sorted or low-cardinality children sort faster, so the
  time ratios would differ; the byte ratios would not for the same sizes and types.
- A ListView whose visible rows span the whole child gains nothing from a sub-range.
- Dictionary: no crossover was measured between ranking all values and another method.
- Nothing here measures a patched arrow-ord; that is a separate step.
