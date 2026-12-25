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

- `sort_list` ranks `values.slice(first offset, last offset - first offset)` and subtracts the
  first offset from each row's bounds.
- `sort_list_view` ranks the child from the smallest offset to the largest end of its rows, and
  subtracts the smallest offset from each row's start. Empty rows are left out of that range,
  since their offsets can be anywhere in the child; this is the rule `list_view_visible_values`
  in arrow-cast and `compute_list_view_bounds` in arrow-row use.
- `sort_list_view` now reads offsets and sizes with `value_offsets()` / `value_sizes()`. The fix
  does not need this. Indexing the plain slices takes about 6 fewer instructions per row than
  indexing through the `ScalarBuffer`s, which pays for part of the new pass.

The gain comes from slicing the child before it is ranked. Without the `slice` call and the
subtractions that go with it, the code is the old code, which is the baseline column below.

Benchmarks: `cargo bench -p arrow --bench sort_kernel --features test_utils -- list`.
The slices are 2^12 rows taken at row 2^17 of a 2^18-row array. Each sliced case has a twin that
sorts the same rows as a compact array (`minify` of the slice). `[4]` is four values per row and no
nulls; `[0-8] nulls` is zero to eight values per row with 10% null rows and 10% null values.

TBD-CRITERION-TABLE

*Method, for your own reference: ten alternating runs of the two benchmark binaries on an idle
4-core virtual machine; Baseline and Proposed are medians over the rounds, Change is the median
of the per-round ratio, Variability its smallest and largest value. Say how you measured when
you replace the numbers. A plain `--save-baseline` / `--baseline` run on a quiet machine is
enough.*

Inputs that get slower. The compact rows above are within run-to-run spread on my machine, so
these are instructions executed per call under valgrind, for arrays of 4,096 rows that are not
sliced, built with the default bench profile:

- Lists: 3 more instructions per row for the two subtractions. That is +0.3% for rows of zero
  to eight random `i64`, and +4% for one value per row over an already sorted child, the
  cheapest list sort there is.
- List views: 7 to 9 more instructions per row for the pass over offsets and sizes and the check
  for empty rows: +0.6% and +11% on the same two inputs. With `codegen-units = 1` the old code
  does not pay for the `ScalarBuffer` indexing, and the difference is 14 to 16 per row: +1.2%
  and +21%.
- Every call slices the child once more, about 400 instructions: +20% for a one-row array, +1%
  for 64 rows.
- A list view whose rows are spread over the whole child, such as the output of `take`, pays for
  the pass and gains nothing.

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
were identical with and without the change, including the order of equal rows (1.2 million arrays in
`../../reviews/arrow-rs-sort-sliced/round2/difftest.md`).*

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

- Numbers and their raw data: `../../benchmarks/candidate/arrow-rs-sort-sliced.md`. The instruction
  counts are in its section 3; the percentages above are computed there.
- If you rerun a small benchmark and see one compact case move by tens of percent in either
  direction, read `../../investigations/arrow-rs-sort-sliced/predictor/README.md` before you
  conclude anything. Sorting one small input repeatedly is learned by the branch predictor.
- Nothing in the description claims an effect on DataFusion or any other project. Keep it that
  way unless you measure one yourself.
- After the pull request is open, the project's benchmark runner can compare against your first
  commit; the comment format is in `../../implementation/arrow-rs-sort-sliced/README.md`.
- Expected labels: `arrow`, `performance` (maintainers set them).
