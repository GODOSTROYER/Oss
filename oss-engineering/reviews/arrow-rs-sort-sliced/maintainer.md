# Maintainer review: rank only the visible child values when sorting lists

Reviewed: branch `sort-sliced-list` (0cd6cf5e benchmarks, 17495e6b fix and test) against main at 11f2fdb6.
Lens: a sceptical arrow-rs maintainer. This was a reading review. Nothing was built, run or measured.

## Verdict

Approve after changes. The approach is right, small and has precedent in the repository. I found no
correctness problem by reading. One test gap should be closed before submission (M1). The rest is minor.

## Findings

### M1 (P2): the all-rows-empty branch of sort_list_view is not tested

- Location: `arrow-ord/src/sort.rs`, `sort_list_view`, `let first = first.min(last);`, and `test_sort_sliced_list_arrays`.
- What is wrong: if every row is empty, `first` is still `usize::MAX` and only this line prevents
  `slice(usize::MAX, 0 - usize::MAX)`, which would panic. No test reaches it. The test case commented
  "Only a null row and an empty row" looks as if it does, but the null row has offset 3 and size 2, so the
  loop counts it and gets the range 3..5.
- How I know: VERIFIED by reading. The loop does not look at validity. The slice (2, 2) has sizes [2, 0].
  The other list view inputs in sort.rs come from `test_sort_list_arrays`, and each has a non-empty row.
  The two files under arrow/tests that mention ListView do not sort. INFERRED: deleting the line leaves the
  tests green. I did not run that mutation.
- Correction: also sort only the empty row, `parent.slice(3, 1)`, and expect `[0]`. Both existing
  `empty_offset` values (0 and `values.len()`) then cover the branch.

### M2 (P3): use OffsetBuffer::first/last, and call the exclusive bound `end`

- Location: `sort_list` and `sort_list_view`.
- What is wrong: `offsets[0]` and `offsets[array.len()]` on `value_offsets()` work, but `OffsetBuffer::first()`
  and `last()` exist for this (#10759), and `list_visible_values` in arrow-cast and `take_list` in arrow-select
  use them. `last` in the new code is an exclusive end, not the last index.
- How I know: VERIFIED by reading.
- Correction: in `sort_list`, use `array.offsets()`, `offsets.first()` and `offsets.last()`. In
  `sort_list_view`, prefer names like `child_start` and `child_end`.

### M3 (P3): no constant-length list view benchmark

- Location: `arrow/benches/sort_kernel.rs`, the list view block.
- What is wrong: the list path has constant-length and random-length inputs. The list view path has only
  random input, but it is the path that gained work for unsliced arrays: a pass over offsets and sizes and an
  empty-row branch. AGENTS.md asks for both well predicted and poorly predicted input, and for the inputs that
  get slower.
- How I know: VERIFIED by reading. Whether the cost is measurable is UNVERIFIED. I expect ranking to dominate.
- Correction: add a sliced and an unsliced `list_view<i64>[4]` pair, or give the measured numbers for the
  existing unsliced list view benchmark in the pull request and say why one input shape is enough.

## Code review

- Correctness (by reading): the child is sliced to the span of the rows and each row range is shifted by the
  same start. Ranking a subset keeps the relative order and the ties, so the comparator returns the same
  results as before. Null rows never reach the closure. Null list view rows with a non-zero size only widen the
  range. Empty list view rows return early, which is needed because their offset can lie outside the range.
- Expected test values: I worked out all four option combinations by hand and they are right.
- Comments: two in the code. The one about empty rows states a real constraint and should stay. The
  "0..0 if all rows are empty" comment explains a sentinel and is acceptable.
- Scope: matches the title. No refactor, no `unsafe`, no new or changed public item.
- `sort_fixed_size_list` needs no change, because `FixedSizeListArray::slice` already slices the child.
- Side effect: `rank` panics on more than `u32::MAX` values, so a small slice of a very large child that
  panicked before can now be sorted (INFERRED).

## Comparison with the rest of the repository

- arrow-cast `list_visible_values` / `list_view_visible_values`: same idea, but they return rebased offset
  buffers because the cast builds a new array. Sort needs only the start, so it does not need the allocation.
- arrow-row `compute_list_view_bounds`: nearly the same loop. It skips empty rows, returns (0, 0) if all are
  empty, and stops early once the whole child is covered.
- arrow-select: `concat_lists` slices the child the same way, `concat_list_view` does not narrow, `take_list`
  uses the visible span only to estimate capacity, and `minify` drops gaps and null rows but copies.
- `minify` before sorting would be one line, but it can copy string children and gather ranges. Not better here.
- Shared helper: I would not ask for one. A helper used by two crates must be `pub`, and AGENTS.md treats such
  items as permanent public API. Issue #7992 asked for visible-value accessors and tustvold objected there.
  A reviewer may still raise that this repeats a loop from arrow-cast and arrow-row, so have this answer ready.

## Benchmark commit

- It is the first commit, as the project asks. Names follow the file's style, and sizes match (2^12 rows).
- The unsliced control is `minify(&sliced)`, so both sides sort the same rows. That is a fair control.
- The parent is 64 times larger than the slice. The speed-up depends on that ratio, so the pull request must
  state it and not present one number as the general gain.

## Precedents, and what I could see

The pages came back summarised by a fetch tool, so comments may be missing and wording is not exact.

- #7996 (same change for RowConverter, merged): alamb asked for a comment saying why only the referenced values
  are encoded, for tests, and for a benchmark. He approved after a separate benchmark pull request.
- #11359 (casts, AI-assisted, merged): approval without written comments, as far as I could see. The inline
  comments on the files page did not load. I read its commit message in the clone: it says plainly that the
  list view range is an overestimate and discloses the AI use.
- #11360 (take capacity, AI-assisted, merged): approval, no review text visible.
- #12008 (dictionary slices, merged): jayzhan211 requested changes. He asked for benchmarks on both sides of the
  threshold, tests that cannot pass silently, and a follow-up issue for the related path.

## Reasons I might stall it, and what would satisfy me

1. No numbers in the pull request. Give before and after results for all six new benchmarks, the slice ratio,
   and the unsliced results.
2. "Does unsliced list view get slower?" Show the unsliced list view result (see M3).
3. "Who hits this?" Name a real case, such as sorting batches sliced from a larger one.
4. "Why not dictionaries?" `sort_dictionary` also ranks all values. Say that it needs a different approach,
   because keys can reference any value, and that it is out of scope.
5. "Why another copy of the bounds loop?" Use the public API answer above.
6. "No test fails without the fix." Expected: main gives correct results, so the tests guard behaviour and the
   benchmarks show the gain. Say so plainly.
7. "Visible" is not exact for list views: values between rows are still ranked. Say so, as #11359 did.
8. AI use and ownership. The commits are authored by Claude and the fix says it is not for upstream as is. The
   contributor must recommit, disclose the AI use, and be able to explain the code without help.
9. Duplicate work. Recheck open pull requests just before submitting.

## Not checked

- Nothing was compiled, tested, linted or benchmarked, and no speed-up was confirmed.
- The search for duplicates used summarised search pages, one of which showed 25 of 42 results. I found no pull
  request or issue for this change, but cannot rule one out.
- #12823 (open) also edits sort.rs. The diff I could see is limited to the lexsort path.
