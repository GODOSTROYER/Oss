# Pull request description draft (not posted)

Repository: apache/arrow-rs, base `main`. The headings are the project's template
(`.github/pull_request_template.md`). Rewrite the text in your own words, and replace every number
with one from your own run. Lines in *italics* are notes to you, not part of the description.

**Title:** `perf(arrow-ord): rank only the visible child values when sorting lists`

*arrow-rs squashes a pull request into one commit that takes this title.*

---

# Which issue does this PR close?

- Closes #NNNN.

# Rationale for this change

`sort_list` and `sort_list_view` rank `array.values()` before they sort the rows. For a sliced
array that is the whole child of the array it was sliced from, so each call ranks values the slice
cannot see. Sorting a 2^12-row slice of a 2^18-row `List<Int64>` takes about as long as ranking the
child of all 2^18 rows.

# What changes are included in this PR?

The first commit adds benchmarks. The second changes the two functions:

- `sort_list` ranks `values.slice(first offset, last offset - first offset)`.
- `sort_list_view` ranks the child from the smallest offset to the largest end of its rows. Empty
  rows are left out of that range, since their offsets can be anywhere in the child; this is the
  rule `list_view_visible_values` in arrow-cast and `compute_list_view_bounds` in arrow-row use.
- Both shift each row's range by the start of the ranked part.

The gain comes from slicing the child before it is ranked. Without that one call in each function
the code is the old code; the other changed lines only shift indices.

Benchmarks: `cargo bench -p arrow --bench sort_kernel --features test_utils -- list`.
The slices are 2^12 rows taken at row 2^17 of a 2^18-row array. Each sliced case has a twin that
sorts the same rows as a compact array (`minify` of the slice). `[4]` is four values per row and no
nulls; `[0-8] nulls` is zero to eight values per row with 10% null rows and 10% null values.

TBD-CRITERION-TABLE

*Method, for your own reference: TBD-METHOD-LINE. Say how you measured when you replace the
numbers. A plain `--save-baseline` / `--baseline` run on a quiet machine is enough.*

Inputs that get slower:

- Every list sort slices the child once more. That is a fixed TBD-FIXED-NS per call, which shows
  only on very small arrays: sorting a one-row list goes from TBD-TINY-BASE to TBD-TINY-CAND.
- List views that are not sliced pay for one pass over offsets and sizes to find the range, with
  nothing to gain. That is the compact `list_view` rows above. It is most visible when the sort
  itself is cheap: 2^12 single-value rows over an already sorted child go from TBD-SORTED1-BASE to
  TBD-SORTED1-CAND. A view of one-value rows is an unusual thing to sort, and a list (not a view)
  with the same rows is TBD-LIST-SORTED1.
- A list view whose rows are spread over the whole child, such as the output of `take`, is
  unchanged: its range is still the whole child.

Not covered:

- For a list view, values that lie between the rows are still ranked, and so are values that only
  null rows point at.
- For a list, values under null rows inside the slice are still ranked.
- `sort_dictionary` ranks every dictionary value in the same way. That needs a different approach
  and is not part of this change.

# Are these changes tested?

Yes. `test_sort_sliced_list` sorts a slice of a list and of two list views whose rows are out of
order and overlap, with a null row that hides values, null values, and an empty row that points
before or after the other rows. It checks all four combinations of `descending` and `nulls_first`,
and a slice that holds only the empty row.

The test also passes without the fix, because results do not change; the benchmarks show the
difference. The existing list tests cover arrays that are not sliced.

*Optional, if you want to mention it and have rerun it: on random sliced arrays the output indices
were identical with and without the change, including the order of equal rows.*

# Are there any significant user-facing changes?

No. No public API changes. The sort is unstable as before.

# AI usage disclosure

*Required by the project. Write what is true for you at the time you post. The facts on the AI
side, for this change as prepared here:*

- *An AI coding assistant (Claude Code) found the problem while profiling arrow-ord kernels on
  sliced inputs, and wrote the patch, the test and the benchmarks.*
- *Independent AI review agents fuzzed the change against an oracle, mutation-tested the test, and
  reproduced the CI checks locally.*

*Your side should say what you did yourself: for example that you read and understand every
line, reran the tests and benchmarks on your machine, and wrote this description. Example
wording, to adapt:*

I used an AI coding assistant (Claude Code) for this change. It found the problem while profiling
kernels on sliced inputs and wrote the first version of the patch, test and benchmarks. I have
reviewed every line, rerun the tests and the benchmarks above on my machine, and can explain and
maintain the change.

---

## Notes for you (not part of the description)

- Numbers and their raw data: `../../benchmarks/candidate/arrow-rs-sort-sliced.md`.
- Nothing in the description claims an effect on DataFusion or any other project. Keep it that
  way unless you measure one yourself.
- After the pull request is open, the project's benchmark runner can compare against your first
  commit; the comment format is in `../../implementation/arrow-rs-sort-sliced/README.md`.
- Expected labels: `arrow`, `performance` (maintainers set them).
