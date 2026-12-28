# Technical briefing: sorting sliced lists in arrow-rs

This briefing describes version 4. The [follow-up](../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md)
found a material regression on compact, shuffled ListViews. The
[narrower change](../implementation/arrow-rs-sort-sliced/list-only/) keeps ListView
unchanged. See the [recommendation](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md)
before choosing a scope.

### If reviewing the List and LargeList pair

The underlying ranking argument in sections 1–8 also applies to that change. The
[short walkthrough](../implementation/arrow-rs-sort-sliced/list-only/) replaces
the line-by-line discussion of version 4. In particular, the narrow change skips
`slice()` for a full span and captures the rank slice in a `move` closure.
Use the [four-case comparison](../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md)
when discussing this pair. The wider review's ListView test, mixed-row cost and
all eight of its benchmark numbers belong to version 4.

Before choosing it, explain these three points in your own words.

1. Why can the first offset be nonzero, including when every visible row is empty?
2. How long must the rank vector stay alive while the sort compares the borrowed slices?
3. Why does this approach need no pass over List rows, and why does that argument
   break down for ListView?

### Trace the six-row test

The [runnable example](sliced_list.rs) uses the values in the
[proposed test](../implementation/arrow-rs-sort-sliced/list-only/0002-fix.diff).
The parent starts with `[0, 0]`. Skipping that row leaves the following
six rows. The child still holds all seven values, `[0, 0, 5, 3, null, 3, null]`.
The six-row slice has offsets `[2, 3, 3, 3, 5, 6, 7]`, so `first = 2` and
`last = 7`. The change ranks the five values in `2..7`. Subtracting two from
each row boundary gives the ranges in the last column.

| Row in slice | List | Original child range | Range in rank vector |
|---:|---|---|---|
| 0 | `[5]` | `2..3` | `0..1` |
| 1 | `null` | `3..3` | Excluded by the outer validity check |
| 2 | `[]` | `3..3` | `1..1` |
| 3 | `[3, null]` | `3..5` | `1..3` |
| 4 | `[3]` | `5..6` | `3..4` |
| 5 | `[null]` | `6..7` | `4..5` |

For ascending order with nulls first, the result is **`[1, 2, 5, 4, 3, 0]`**.
The null list comes first. The empty list is a prefix of every nonempty list.
The next row, `[null]`, is a valid list whose first element sorts before any
integer. Of the two rows starting with 3, the shorter prefix sorts first. The
row starting with 5 comes last.

Now take just rows 1 and 2. These have offsets `[3, 3, 3]` and an empty
ranked span. The outer validity information still distinguishes the null
list from the valid empty list. The vector owning the ranks must remain alive
until the row comparisons finish, even when the iterator copies the borrowed
slice into its closure.

The example runs both offset widths, all four orderings, four slice lengths
(6, 4, 2 and 0), and every limit from zero to one past each length. Both the
baseline and proposed kernels passed. The [benchmarks](../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md)
measure how much work the change avoids.

After [creating the two worktrees](../repositories/pins.md#recreate-a-pair-of-trees)
with `variant=list-only`, run the following commands. They use temporary Cargo
projects and leave the Arrow checkout unchanged. If you already built the
[measurement harness](../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md#8-verification-and-repetition),
use `build="$out/build"` and skip the first two lines.

```bash
build="$work/example-build"
sh "$oss/investigations/arrow-rs-sort-sliced/final/harness/build.sh" "$work/base" "$work/cand" "$build"
for side in base cand; do
    mkdir -p "$build/$side/examples"
    cp "$oss/learning/sliced_list.rs" "$build/$side/examples/"
    (cd "$build/$side" && CARGO_TARGET_DIR="$build/target-$side" \
        cargo run --locked --release --example sliced_list) > "$build/example-$side.txt"
done
cmp "$build/example-base.txt" "$build/example-cand.txt"
cat "$build/example-cand.txt"
```

### Version 4 reference

Upstream commit for the code excerpts and original results is `11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a` (main, 2026-12-25).
Patch: `../implementation/arrow-rs-sort-sliced/`.

How to use it: read sections 1 to 8 with the code open, apply the patch and run the commands
in `../implementation/arrow-rs-sort-sliced/README.md` yourself, then answer the ten questions
in section 17 without looking. Where you cannot, that is what to study before submitting.

## 1. Architecture overview

An Arrow array is a set of immutable, reference-counted buffers plus a logical type.

- A **`ListArray`** (`List<T>`) has an offsets buffer of `len + 1` 32-bit integers, a child array
  `values` holding all elements of all rows end to end, and an optional validity bitmap.
  Row `i` is `values[offsets[i] .. offsets[i + 1]]`. `LargeListArray` is the same with 64-bit
  offsets. In arrow-rs both are `GenericListArray<O>`.
- A **`ListViewArray`** (`ListView<T>`) has an offsets buffer and a sizes buffer, `len` entries
  each. Row `i` is `values[offsets[i] .. offsets[i] + sizes[i]]`. Rows may appear in any order
  in the child, may overlap, and may share elements. `GenericListViewArray<O>` in arrow-rs.
- A **`FixedSizeListArray`** has no offsets: row `i` is `values[i * size .. (i + 1) * size]`.

**Slicing** an array (`array.slice(offset, length)`) is meant to cost nothing. For a list it
slices the offsets (and sizes, and validity) and keeps the whole child by cloning its `Arc`:
`arrow-array/src/array/list_array.rs:415` and `list_view_array.rs:387` both say
`values: self.values.clone()`. So for a sliced list, **`array.values()` still returns every
element of the parent**. Only the offsets say which part the slice uses. A fixed-size list
cannot do that (it has no offsets to carry a starting point), so its `slice` slices the child.

The workspace is split into crates. The ones that matter here:

| crate | role |
|---|---|
| `arrow-array`, `arrow-buffer`, `arrow-schema` | array types, buffers, data types |
| `arrow-ord` | ordering kernels: `sort.rs`, `rank.rs`, `cmp.rs`, `partition.rs` |
| `arrow-select` | `take`, `filter`, `concat`, `minify`, dictionary garbage collection |
| `arrow-row`, `arrow-cast` | row format and casts; both already fixed the same class of problem |
| `arrow` | the facade crate; also holds the criterion benchmarks (`arrow/benches/sort_kernel.rs`) |

## 2. The subsystem: `arrow-ord/src/sort.rs` and `rank.rs`

Public entry points: `sort`, `sort_limit`, `sort_to_indices`, `lexsort`, `lexsort_to_indices`.
`sort` and `sort_limit` call `sort_to_indices` and then `take`. `lexsort_to_indices` with exactly
one column also calls `sort_to_indices` (`sort.rs:971`); with several columns it compares rows
with comparators and never ranks. Run-end encoded arrays sort their (sliced) run values with
`sort_to_indices` too, so a run-end encoded array of lists reaches the same code.

`sort_to_indices` (`sort.rs:263`):

1. returns at once for an empty array or `limit == Some(0)`;
2. `partition_validity` splits the row numbers into `value_indices` (valid rows) and
   `null_indices` (null rows);
3. dispatches on the data type. `List`/`LargeList` go to `sort_list`, `ListView`/`LargeListView`
   to `sort_list_view`, `FixedSizeList` to `sort_fixed_size_list`, `Dictionary` to `sort_dictionary`.

The list functions do not compare child values while sorting rows. They first turn every child
element into a small integer, its **rank**, and then sort rows by comparing slices of ranks:

- `child_rank(values, options)` calls `rank::rank`, which sorts `(value, position)` pairs for
  the whole child and writes one `u32` per element: its position in sorted order. Equal values
  get the same rank (the highest of their positions). All nulls share one rank that is either
  below every valid rank (nulls first) or above (nulls last).
- Each valid row becomes `(row_number, &rank[start..end])`.
- `sort_impl` sorts those pairs with `Ord::cmp` on the `&[u32]` slices, which is lexicographic
  order: first differing element decides, a prefix is smaller than a longer list. For
  `descending` it reverses that comparison. Then it writes null rows before or after.
  With a `limit` it does a partial sort.

Ranking makes the row comparison cheap (compare integers, no dynamic dispatch, no string
comparison), at the price of one sort of the child up front. That price is the issue.

`rank` only supports primitive, boolean, string, binary and view children (`can_rank`), so a
list is sortable only if its child is one of those. A list of lists is not.

## 3. Execution flow, before and after

Take a parent with 262,144 rows of about four `i64` each (about one million child elements) and
sort one slice of 4,096 rows from the middle.

Before:

1. `partition_validity`: 4,096 row numbers.
2. `sort_list`: `child_rank(array.values())`. `values()` is the parent's child: **1,048,576
   elements** are copied into pairs, sorted, and given ranks.
3. 4,096 rank slices are built and sorted.

After:

1. as before;
2. `first = offsets[0]`, `last = offsets[len]`; `array.values().slice(first, last - first)` is the
   16,384 elements the slice can see. Only those are ranked;
3. rank slices are built with `offset - first`, and sorted as before.

Step 2 is the whole change for lists. For list views, step 2 first has to find the range
(section 6).

## 4. The original bottleneck

The archived ten-round run used a shared four-vCPU machine with substantial timing noise.

- A 4,096-row slice of a 262,144-row `List<Int64>` with four values per row took 46.95 ms
  on the baseline and 0.68 ms with version 4. The baseline took 0.56 ms for the same rows
  as a compact array. These are separate medians.
- A separate allocation experiment used random lengths of 0 to 8 without nulls. The
  baseline requested 21,139,088 bytes for one slice, versus 461,748 for its compact twin.
  With version 4 both requested 461,860 bytes.
- Sorting all 262,144 rows as 1, 8, 32 or 128 slices requested 29 MB, 176 MB, 681 MB
  or 2,697 MB in total on the baseline. Version 4 requested about 29.4 MB in all four cases.
- The [profile](../investigations/arrow-rs-sort-sliced/repro/REPORT.md) placed 99.1% of
  samples in `rank` or its callees for 32 slices.

## 5. Root cause

Two facts combine:

1. `GenericListArray::slice` and `GenericListViewArray::slice` keep the whole child.
2. `sort_list` and `sort_list_view` pass `array.values()` to `child_rank` without narrowing it.

Neither is wrong on its own. Slicing is supposed to be free, and `values()` is documented to
return the child. The kernel simply did not account for slices. The same oversight was fixed
in the row format (#7996), in `concat` (#11270), in casts (#11359) and in `take` (#11360).

History: rank-based list sorting came in with #4613 (release 46.0.0, August 2023); before that
the kernel sorted `values.value(i)` per row and did not have this scaling. List views got the
same code in #9347 (release 58.0.0, February 2026). A positive `limit` still requires ranking. A zero limit returns immediately.

## 6. The algorithm

**Lists.** Offsets never decrease, so every row of the slice lies in
`offsets[0] .. offsets[len]`. Rank `values.slice(offsets[0], offsets[len] - offsets[0])`, and
subtract `offsets[0]` from every row's start and end when taking its rank slice.

**List views.** There is no such guarantee: rows can be anywhere. One pass over the offsets and
sizes of the rows finds `min_offset`, the smallest start, and `max_end`, the largest end, taking
only rows whose size is not zero. Rank `values.slice(min_offset, max_end - min_offset)` and
subtract `min_offset` from each row's start.

Two details in the list view case are easy to get wrong:

- **Empty rows.** A row of size 0 may have any offset from 0 to the child length; the format
  does not tie it to its neighbours (the format specification's own ListView example gives its
  empty row offset 0). If empty rows took part in the range they could stretch it back to the
  start of the parent's child and undo the gain. If their offset were rebased like the others,
  `offset - min_offset` could underflow, or the empty range could start past the end of the
  ranks and panic. So empty rows are skipped when finding the range and get an empty rank slice
  directly.
- **All rows empty (or no rows with elements).** Then `min_offset` is still `usize::MAX` and
  `max_end` is 0. `min_offset.min(max_end)` turns that into the range `0..0`.

The pass looks at all rows, including null ones. Null rows are never compared, so including
their ranges cannot change the result; a single nonempty null row can extend the range across the entire child. Reading the two buffers straight through is cheaper than going through the list of
valid row numbers, and it is the same rule `arrow-cast` uses (`list_view_visible_values`).

## 7. Complexity

Let `n` be the rows of the slice, `V` the child elements in the range used, `C` the child
elements of the parent, and `L` the maximum list length.

| | before | after |
|---|---|---|
| ranking time | `O(C log C)` | `O(V log V)` |
| ranking memory | about 20 bytes per parent child element for `i64` (16-byte pair + 4-byte rank) | the same per element in the range |
| row sort | `O(n log n)` comparisons of up to `L` integers | unchanged |
| extra work added | none | lists: nothing per row beyond two subtractions; list views: one pass over `n` offsets and sizes |

For a compact list with no unused prefix or suffix, `V = C`. Added work includes one `slice()` of the child (about 400 per call), two subtractions per row for
lists (2 to 3 per row), and for list views the extra pass plus the empty-row check (7 to 16 per
row, depending on how the crate is compiled).

For contiguous, disjoint List slices covering the parent, each child value is now ranked
once across the `k` calls. Overlapping or scattered ListViews may still rank a value many times.

## 8. Correctness invariants

The claim: ranking only the range gives **the same order** as ranking the whole child.

- For two elements `x`, `y` inside the range, whether `rank(x)` is below, equal to or above
  `rank(y)` depends only on how `x` and `y` compare with each other (or on the null rule), not
  on which other elements are present. Removing elements outside the range changes the rank
  numbers but not any pairwise answer. This needs a total order whose equality agrees with it;
  integers use `Ord`, floats use `total_cmp` and bit equality, strings and binaries compare bytes.
- Rows are compared as slices of ranks with lexicographic order, which only ever uses pairwise
  element comparisons and lengths. So every row comparison has the same answer as before.
- **Nulls in the child.** All nulls share one rank, below or above all valid ranks. That holds
  within any subset.
- **Descending.** `child_rank` always ranks ascending and flips `nulls_first` when the sort is
  descending; `sort_impl` reverses the row comparison. None of that depends on the child's contents.
- **Null rows.** They go to `null_indices` and never read a rank.
- **Empty rows.** An empty rank slice, as before.
- **Ties between rows.** The row sort is unstable. The tests found the same order among
  equal rows on both sides. The API makes no guarantee about that order.
- **Range arithmetic.** For non-empty rows `min_offset <= offset` and
  `offset + size <= max_end`, so `offset - min_offset` cannot underflow and the rank slice is in
  bounds. The new test and deliberate breakages exercise this invariant.

The [round 2 comparison](../reviews/arrow-rs-sort-sliced/round2/difftest.md) checked
1.2 million arrays against an independent oracle and compared index dumps to the baseline.
They matched. That count includes empty inputs. The [newer-main run](../reviews/arrow-rs-sort-sliced/round2/verification.md)
rechecked the first 400,000 seeds and reproduced the digest. Some artificial mutations
survived by widening the range without changing the order. The benchmarks check that part
of the change.

## 9. Performance methodology

- **Benchmarks first.** The first commit adds eight Criterion cases. Both List and ListView
  have a constant length of four with no nulls and a random length from zero to eight with
  nulls. Each has a sliced and compact case. Use the first commit as the benchmark baseline.
- **Interleaved A/B.** The archived comparison alternated two binaries over ten rounds,
  switching the first side each round. All raw samples are kept. A fixed-work canary varied
  substantially on the VM despite low load.
- **What is reported.** The median across rounds of criterion's median for each side, the
  range across rounds, and the ratio computed per round (the two runs of a round are adjacent
  in time, which can reduce the effect of slow drift). A rough bootstrap interval of the median ratio
  shows whether a small difference is distinguishable from round-to-round variation.
- **Deterministic evidence.** Count requested bytes with a global allocator around one
  call. Cachegrind counts instructions for a particular binary and input. These metrics
  show work performed. The follow-up also times cases where branch behavior matters.
- **Slower inputs.** Unsliced arrays, tiny arrays, degenerate rows (one element,
  already-sorted child, all empty) and a list view produced by `take` were measured on
  purpose, because a fixed cost shows up most where the sort itself is cheapest.
- **Small inputs and the branch predictor.** A first run showed one 4,096-row Boolean case
  twice as slow with the fix. The same binaries were at parity in a fresh
  process, the instruction count differed by 4%, the time was inside the standard library's
  sort, and a stand-alone program with no Arrow code sorts one fixed 4,096-row input 2.5 times
  faster than inputs it has not seen. The harness now rotates through 64 inputs and runs each
  case in its own process. The write-up is
  `../investigations/arrow-rs-sort-sliced/predictor/README.md`. Know this story: a maintainer
  who reruns a small benchmark may see the same kind of swing in either direction.
- **Build profile.** arrow-rs sets no release or bench profile, so `cargo bench` uses Cargo's
  default (16 codegen units, no LTO). Per-row instruction counts differ with one codegen unit,
  so name the profile when you quote them.
- **Limits.** Both runs use virtualized x86-64. Branch simulation models a predictor. It cannot
  measure a hardware misprediction rate or establish the cost on Arm.

## 10. Line by line

`sort_list` (applies to `List` and `LargeList`):

```rust
let first = array.offsets().first().as_usize();
let last = array.offsets().last().as_usize();
```
`array.offsets()` is the slice's own offsets as an `OffsetBuffer`: `len + 1` values, never
empty, never decreasing. `first()` is the start of the first row and `last()` the end of the
last row, so they bound every row. For a sliced array `first` is usually not 0. `take` and the
cast helper in the same repository read the bounds the same way, and
`arrow-string/src/substring.rs` combines these accessors with `value_offsets()` as this code does.

```rust
let rank = child_rank(&array.values().slice(first, last - first), options)?;
```
Slice the child (no copy: it clones buffer references and adjusts offset and length) and rank
only that. `rank[0]` now corresponds to child element `first`.

```rust
let offsets = array.value_offsets();
```
Unchanged from the old code. The same offsets as a plain `&[O]`. Rows are indexed through this
and not through the `OffsetBuffer`, because each index through the buffer rebuilds the slice
from a byte pointer and a byte length; in the default build profile that showed as 3 more
instructions per row.

```rust
let end = offsets[index as usize + 1].as_usize() - first;
let start = offsets[index as usize].as_usize() - first;
(index, &rank[start..end])
```
Rebase each row's bounds. Cannot underflow because every offset is at least `offsets[0]`.

`sort_list_view` (applies to `ListView` and `LargeListView`):

```rust
let offsets = array.value_offsets();
let sizes = array.value_sizes();
```
The old code had `array.offsets()` and `array.sizes()` here, which return the buffers
(`&ScalarBuffer<O>`). These return the same data as plain slices. It is a small separate
optimisation, not part of the fix: indexing a plain slice saved about 6 instructions per row
in the default build profile, which pays for part of the new pass below. With one codegen unit
the compiler removes the difference by itself. Say this in the pull request, because a
reviewer will ask why these two lines changed.

```rust
// Empty rows are left out because their offsets can point anywhere in the child
let mut min_offset = usize::MAX;
let mut max_end = 0;
for (offset, size) in offsets.iter().zip(sizes.iter()) {
    let (offset, size) = (offset.as_usize(), size.as_usize());
    if size != 0 {
        min_offset = min_offset.min(offset);
        max_end = max_end.max(offset + size);
    }
}
```
One pass for the smallest offset and largest end over non-empty rows. `offset + size` cannot
overflow for a valid array, because the constructor checks every row ends inside the child.
The names are the ones `compute_list_view_bounds` in arrow-row uses.

```rust
// 0..0 if all rows are empty
let min_offset = min_offset.min(max_end);
```
If every size is zero, `min_offset` is still `usize::MAX` and `max_end` is zero.
Taking the minimum makes the range `0..0`. Omitting this step would make the next
subtraction underflow. The test sorts a slice containing just an empty row. An all-null
view also hits this case if its sizes are zero. Null rows with values still widen the span.

```rust
let values = array.values().slice(min_offset, max_end - min_offset);
let rank = child_rank(&values, options)?;
```
As for lists.

```rust
let size = sizes[index as usize].as_usize();
if size == 0 {
    return (index, &[][..]);
}
let start = offsets[index as usize].as_usize() - min_offset;
let end = start + size;
(index, &rank[start..end])
```
Empty rows get an empty slice and their offset is never used. Other rows are rebased.

The test `test_sort_sliced_list` builds one parent list and two parent list views that show
the same rows (the views have their rows out of order and overlapping, with the empty row
pointing before or after everything else), slices rows 1..7, and checks the exact index order
for all four option combinations, plus a one-row slice holding only the empty row. Why each
part is there:

- rows 1..7 of 8, so the range starts after child element 0 (catches a missing rebase) and the
  ListView span ends at the child length. For List the span is `2..9` of 10 elements,
  so passing 9 as a length from offset 2 would overrun the child.
- a null row that hides two elements, and null elements, with all four option sets (catches the
  child being ranked with the wrong null order);
- for views, an empty row at offset 0 and at the child length (catches both ways of mishandling
  an empty row's offset);
- the slice with only the empty row (catches a missing all-empty case).

It passes on the unfixed code too, because results do not change. It is a regression test for
the new arithmetic, not a demonstration of the speed-up; the benchmarks are that.

## 11. Tradeoffs

- Calls reaching these kernels pay for one `slice()` of the child, about 400 instructions. That is 20% of a
  one-row sort (1,974 to 2,366) and 1% of a 64-row sort.
- Unsliced lists pay two subtractions per row: 3 instructions per row in the default build
  profile, 2 with one codegen unit. That is 0.3% for rows of 0 to 8 random `i64` and 4% for the
  presorted one-value case.
- Unsliced list views pay one extra pass over offsets and sizes: 7 to 9 instructions per row in
  the default profile, 14 to 16 with one codegen unit. That is 0.6 to 1.2% for rows of 0 to 8
  random `i64`, and 11 to 21% for one value per row over an already sorted child.
- These instruction counts apply to the particular binary and input. On the first VM small
  timing differences varied substantially. A one-row List was slower in all eight paired
  rounds. On newer main, 2,048 empty rows shuffled among 2,048 singletons cost
  24.7% more time for a full sort and 55.7% more with a limit of one. The case with
  alternating empty and singleton rows cost 0.6% more time for a full sort. The
  [controlled experiment](../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md)
  explains why instruction counts alone miss the risk.
- The list view range includes nonempty null rows. Using only valid rows costs another
  indirect lookup per row, but can eliminate a large hidden range.
- A list view whose rows are spread across the whole child (the output of `take` or `filter`)
  gains nothing: its range is the whole child.
- Elements hidden under null list rows inside the slice are still ranked. They are bounded by
  the slice.

## 12. Rejected alternatives

- **Call `minify` first**. It makes a compact array, which also avoids ranking hidden values.
  On the pinned Int64 case, building and sorting a compact copy on the baseline requested
  610,888 bytes compared with 461,860 for sorting the slice directly with version 4. The
  archived timings do not establish a consistent time advantage over `minify`. Newer main
  also includes [#12896](https://github.com/apache/arrow-rs/pull/12896).
- **Mask the unused values of a list view** (the second implementation, `impl-b`): null out the
  child values between rows when under half the range is used. This also fixes `take` and
  `filter` output. It works, but adds a threshold, a boolean special case and a `nullif` call.
  Kept as a possible follow-up, not part of the smallest change.
- **Gather the referenced elements with `take`**: copies even when everything is used, and
  copies string bytes.
- **Compare rows with a comparator instead of ranking**: changes the cost of every list sort,
  not only sliced ones.
- **A new public accessor for "visible values"**: issue #7992 discussed that trap and a
  maintainer argued against adding accessors; the private helpers in `arrow-cast` cannot be
  called from `arrow-ord`, and a shared public helper would be new API.
- **Range over valid rows only** (the first candidate): 19.7 extra instructions per row on
  random-length views compared with 12.8 for the direct buffer pass before accessor changes.
  It has one real advantage, which a reviewer found: a list view that breaks the format in a
  null row (only possible through unchecked constructors or FFI) keeps sorting, where the
  chosen form panics. The format requires null rows to be in bounds, and the two existing
  helpers in arrow-cast and arrow-row read null rows the same way, so this was accepted.
- **Dropping the empty-row handling**: the code would be three pieces shorter and still
  correct, because an empty row's offset would simply widen the range. Rejected because one
  empty row at offset 0 in a slice (the format's own example has one, and arrow-cast writes
  offset 0 for empty rows when it narrows a list view) would stretch the range back to the
  start of the parent's child and undo the gain.
- **Handling dictionaries in the same change**: a different trade-off that needs a threshold.
  Separate change (section 13).

## 13. Possible follow-ups

1. Dictionary arrays with many unused values. The [review](../reviews/arrow-rs-sort-sliced/dict.md)
   found copy costs in the compaction prototype. Evaluate masking and a threshold separately,
   accounting for [#12887](https://github.com/apache/arrow-rs/pull/12887) on newer main.
2. List views from `take`/`filter` (the mask above), if anyone reports it.
3. Other places that read a whole child or dictionary for a slice, found in the same
   investigation: `concat` of list views, run-end encoded comparison (`cmp.rs` copies all run
   ends), dense unions in the row format. Each needs its own check for duplicates and its own
   benchmark first.

## 14. Likely maintainer objections, and 15. evidence-based answers

| Objection | Answer |
|---|---|
| "Who sorts sliced lists?" | Any caller that sorts slices of a larger batch by one list key. In DataFusion 56 that is `ORDER BY` or `PARTITION BY` a single list column without `LIMIT` over batches larger than the batch size, and partial sorts. It is narrow, and you should say so. The kernel still should not do work proportional to data the slice cannot see; the project fixed the same thing in four other kernels. |
| "Why not `minify` before sorting?" | On the measured Int64 slice, precompaction copies visible values and needs caller intervention. A child slice shares its buffers. Compare the requested bytes in [section 5](../benchmarks/candidate/arrow-rs-sort-sliced.md). |
| "List views that are not slices get slower." | There is an extra scan. Its cost depends on row lengths and predictability. Show the [mixed-row comparison](../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md) and discuss a List-only change if necessary. |
| "Why not reuse `list_view_visible_values` from arrow-cast?" | It is private to `arrow-cast`, which `arrow-ord` does not depend on, and it builds a new offsets buffer that the sort does not need. Happy to move a helper if they say where. |
| "Why this much test code?" | Explain how the cases catch a bad slice length, rank ordering with nulls and offsets on empty rows. The [mutation tests](../reviews/arrow-rs-sort-sliced/round2/difftest.md) also show which changes can escape detection. |
| "Does tie order change?" | The kernel is unstable and promises none. The archived comparison found identical index vectors for 1.2 million arrays. |
| "Is this AI-generated?" | Yes, and the pull request says so. Only say you understand it if section 17 holds. |

## 16. Reading list

- Arrow columnar format, sections "Variable-size List Layout" and "ListView Layout":
  https://arrow.apache.org/docs/format/Columnar.html
- `arrow-array/src/array/list_array.rs` and `list_view_array.rs`: the doc comments on the
  types, and `slice`.
- `arrow-ord/src/rank.rs`: 460 lines, worth reading in full once.
- arrow-rs CONTRIBUTING.md, sections "Performance Improvements" and "AI Generated
  Submissions", and AGENTS.md.
- The precedents, to see what review looked like: #7996, #11359, #11360, #11270; and issue
  #7992 on the `values()` trap.
- Criterion's user guide on how it measures and what its estimates mean:
  https://bheisler.github.io/criterion.rs/book/
- Rust standard library documentation for `slice::sort_unstable_by` (unstable means equal
  elements may be reordered).

## 17. Ten questions a maintainer could ask

Answer each aloud before reading the answer.

1. **What does `values()` return for a sliced `ListArray`, and why?**
   The parent's whole child. `slice` keeps the child and slices only offsets and validity, so
   that slicing is O(1).

2. **Why is ranking a sub-range safe? Could it change the result?**
   Rank order between two elements depends only on those two elements; rows are compared only
   through such pairwise results and lengths. So no comparison changes. Ties and nulls keep a
   shared rank within any subset.

3. **Why are empty list view rows special?**
   Their offset is unconstrained (0 to child length). Including them could widen the range to
   the whole child; rebasing them could underflow or index past the ranks. They are skipped
   for the range and given an empty slice.

4. **What happens when every row is empty or the array has no valid rows?**
   When every ListView size is zero, the range becomes `0..0`. A List with exclusively
   zero-length rows uses `first..first`. An all-null input can have nonempty physical rows.
   Those may still be ranked, even though no row comparison uses them.

5. **Which inputs get slower, and by how much?**
   One child `slice()` adds about 400 instructions, around 20% on a one-row sort.
   Unsliced lists: 2 to 3 instructions per row (0.3% on ordinary rows, 4% in the presorted case). Unsliced
   list views: 7 to 16 per row for the extra pass (about 1% on ordinary rows, 11 to 21% for
   one presorted value per row). A list view whose rows are spread over the whole child pays
   the same pass and gains nothing. Quote the benchmark document for the timings.

6. **Why does `FixedSizeList` not need this?**
   Its `slice` slices the child, because without offsets there is nowhere else to record the start.

7. **Does `limit` avoid the cost today? Does a multi-column `lexsort`?**
   A zero limit returns early. For positive limits, ranking happens first. Multi-column lexsort never ranks; it uses
   comparators. Single-column lexsort delegates to `sort_to_indices` and is affected.

8. **Why not fix `slice` or `values()` instead?**
   Making `slice` slice the child would change offsets semantics for every user of lists and
   is not possible for list views in general. A new accessor is new public API, which a
   maintainer argued against in #7992. Each kernel narrowing its own input is what the
   project has done so far.

9. **How do you know the benchmark numbers are real?**
   The [report generator](../benchmarks/scripts/fill_report.py) recalculates all 160 Criterion
   medians from samples. Every paired slice ran faster in the archived run. The paired median
   reductions were 98.4% to 98.8%. The compact controls were noisy, so also look at allocation
   requests, instructions and the separate mixed-row timing run.

10. **What did the AI do and what did you do?**
    Be exact and truthful. At the time of writing: the investigation, code, test and
    benchmarks were produced by AI agents. Independent agents reviewed the code.
    Codex completed the report, follow-up measurements and documentation review. Your part is
    what you actually do from here: reading the code, rerunning tests and benchmarks,
    rewriting the text. Do not claim more than that.

**Where you probably need more depth before submitting** (check yourself):

- Read `rank_impl` until you can explain the tie handling loop without notes.
- Build a sliced `ListViewArray` by hand in a scratch program and print `offsets()`, `sizes()`
  and `values().len()`.
- Run the benchmark yourself once with and without the fix and compare with the figures here.
- Be able to say what `sort_unstable_by` guarantees and what it does not.

## 18. Before you submit: a short review with yourself

- Can you answer the ten questions without notes?
- Did the tests and the eight benchmarks run on your machine, and are your numbers in the pull
  request (not the ones from this workspace)?
- Is the issue and pull-request text in your own words?
- Is the AI usage section accurate about who did what?
- Did you repeat the duplicate search and rebase on current main the same day?
