# Design options: `sort_to_indices` on sliced List / ListView / Dictionary arrays

Upstream: apache/arrow-rs, pinned at `11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a` (main, 2026-12-25).
File: `arrow-ord/src/sort.rs` (`sort_list`, `sort_list_view`, `sort_dictionary`, `child_rank`).

## Status on December 27

The original options below record the design before implementation. [Version 4](../../implementation/arrow-rs-sort-sliced/)
uses the smallest span covering **all nonempty ListView rows**, including null rows
with nonzero sizes. Empty rows contribute no offsets to the span.

The [correctness checks](../../reviews/arrow-rs-sort-sliced/round2/verification.md)
support requirements 1 and 3. **Version 4 fails the performance goal in requirement 2
on some inputs.** On the newer Arrow revision, unsliced ListViews with 2,048 empty
rows shuffled among 2,048 singletons took 24.7% longer at the median paired ratio.
All ten pairs were slower. With a limit of one, the increase was 55.7%.
[The follow-up](../../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md) separates
the branch simulation, native timings and experiments. See the
[contribution report](../../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md)
for the current recommendation.

## Problem (verified by reading the code at the pinned commit)

`sort_list` and `sort_list_view` call `child_rank(array.values())`. `values()` of a
sliced `GenericListArray` / `GenericListViewArray` is the parent's whole child array;
only the offsets are sliced. `rank` sorts the whole child, so sorting a slice of `n`
rows costs `O(C log C)` time and `O(C)` memory, where `C` is the length of the parent's
child, not of the slice's visible elements. Sorting a parent in `k` slices does `k` full
child sorts. `FixedSizeListArray::slice` slices its child, so it is not affected.

`sort_dictionary` ranks every dictionary value, whatever the number of keys in the batch.
That is a different trade-off (ranking is the right choice for small dictionaries) and is
treated as a separate follow-up.

`rank` accepts primitive, boolean, byte and byte-view children only (`can_rank`), so the
child of a sortable list is always one of those.

## Option A: rank only the visible span (recommended for the first change)

- List / LargeList: `first = offsets[0]`, `last = offsets[len]`; rank
  `values.slice(first, last - first)` and index it with `offset - first`.
- ListView / LargeListView: one pass over the valid, non-empty rows for `min(offset)` and
  `max(offset + size)`; rank that span and index with `offset - min`.
- Ranks from a subset keep the relative order and equality of the values in it, so every
  comparison between two visible lists gives the same result as before.
- Cost: `O(V log V)` for `V` visible child elements. Unsliced arrays do the same work as
  today (ListView pays one extra pass over offsets and sizes).
- About 20 lines. No new public API, no `unsafe`.

Limits: a ListView whose rows point sparsely across the whole child (output of `take` or
`filter`) has a span equal to the whole child and gains nothing. A sliced List whose
null rows hide non-empty ranges still ranks those hidden elements.

## Option B: gather the referenced child elements

Build the list of child ranges that valid rows reference, `take` them into a compact
child, rank that. Covers sparse ListViews and hidden payloads under nulls. Costs a copy
of the child even when everything is referenced, so it needs a density rule, and it is
more code in a hot path. Worth it only if a benchmark shows sparse ListViews matter.

## Option C: compare lists directly, no ranking

Sort row indices with a comparator over child elements (`make_comparator`). No up-front
cost, so it wins for small slices and for `limit`; it loses on long lists and large
inputs because every comparison goes through dynamic dispatch. This replaces the
algorithm and changes the performance profile of every list sort. Out of scope.

## Decision

Option A for List, LargeList, ListView and LargeListView in one small change, with the
benchmark as the first commit. Measure whether B is needed for ListView; if so, propose
it later. Dictionary is a separate change with its own benchmarks on both sides of the
size threshold.

## What must hold

1. Sorted output is the same multiset of indices, and the values in sorted order are
   identical to the current implementation for every combination of `descending`,
   `nulls_first` and `limit`. Tie order may differ only where the sort is already
   unstable.
2. Unsliced inputs are not slower beyond noise.
3. Empty lists, null rows (with and without hidden payloads), all-null arrays,
   zero-length slices, slices at the start, middle and end, and offsets that do not
   start at zero are covered by tests.

## Outcome (2026-12-25, after the investigation)

Two agents implemented the change independently from the same benchmark commit, and a
third built a Dictionary prototype. Their notes are in `impl-a/`, `impl-b/` and `dict/`.

**Chosen: Option A as built in `impl-a`**, integrated in the worktree
`/home/user/upstream/arrow-rs-wt/final` (branch `sort-sliced-list`).

- List / LargeList: rank `values.slice(offsets[0], offsets[len] - offsets[0])` and rebase
  the row offsets. No extra pass.
- ListView / LargeListView: one pass over the valid rows finds the smallest start and the
  largest end of the non-empty rows; that range is ranked.

**Correction to Option A as first written above.** It said to index every row with
`offset - min`. A valid empty ListView row may have any in-bounds offset, including one
below `min` or above `max`, so that subtraction can underflow or give a start past the end
of the ranks. Empty rows must get an empty slice without their offset being used, and
they must not widen the range (the format specification's own ListView example gives its
empty row offset 0, which would pull the range back to the start of the parent's child).
The reproduction agent found this before any code was written; both implementations
handle it and both tests cover it.

**Not included: the ListView mask from `impl-b`.** `impl-b` also nulls out the child values
between the rows when under half of the range is used, which makes the output of `take`
and `filter` on a ListView fast as well (they keep the whole child). It works, but it adds
a threshold, a Boolean special case and an `arrow_select::nullif` call to a hot path, and
the project asks for the smallest change that does what the title says. It is recorded as
a possible follow-up, with its measurements in `impl-b/NOTES.md` and `impl-b/strategies.md`.

**Not included: hidden elements under null List rows.** Elements of null rows inside the
slice are still ranked. They are bounded by the slice, and handling them slowed full
lists with cheap children in `impl-b`'s experiment.

**Why not call `minify` first.** `arrow_select::minify` produces the same compact array but
copies the visible child values. Slicing copies nothing. The measured difference is in
`../../benchmarks/candidate/arrow-rs-sort-sliced.md`.

**Tie order.** Requirement 1 above allowed tie order to change. In practice it does not:
the row sort receives the same rows in the same order and the same answer to every
comparison, and the reproduction agent's 60,000-array check found identical index vectors,
ties included. This is an observation, not a guarantee the kernel makes.

**Dictionary** stays a separate change. The [later review](../../reviews/arrow-rs-sort-sliced/dict.md)
found that the initial compaction threshold was unsuitable for wide values. See
[decision D14](../../DECISIONS.md) before considering that experiment.
