# Version 4 draft for List and ListView

**Review the regression before using this draft.** The [narrower alternative](list-only-draft.md)
leaves ListView untouched. [The report](CONTRIBUTION-REPORT.md) explains the trade-off.

**Proposed title**  `perf(arrow-ord): narrow child ranking when sorting sliced lists`

No pull request or issue has been filed. Before posting, enable CI in your fork, recheck
ownership, replace the measurements with your own, and rewrite the text. The headings below
follow the [Arrow template](https://github.com/apache/arrow-rs/blob/aa1980e4f29f03b730d1448a38985508e10cfe28/.github/pull_request_template.md).

---

# Which issue does this PR close?

No issue number yet. Add the closing reference after filing the issue.

# Rationale for this change

Slicing a List or ListView retains its parent's child array. `sort_to_indices` passed that
entire child to `child_rank` even when the sort needed only a small part of it. Sorting 32
consecutive slices could rank the same child 32 times. A positive limit still incurs that work.

# What changes are included in this PR?

The first commit adds eight `sort_kernel` benchmarks. The second narrows the child before
ranking it and rebases the row bounds. Ranking a subset preserves the relative order and
equality of all values used in row comparisons.

- List and LargeList use the first and last offsets.
- ListView and LargeListView scan offsets and sizes once. Nonempty rows determine the lowest
  offset and largest end. An empty row may point outside that range, so it gets an empty
  rank slice directly. All-empty views use `0..0`. The scan includes nonempty null rows
  and keeps any gaps in the range.
- ListView reads plain slices via `value_offsets()` and `value_sizes()`. That reduced
  indexing work in the default build. It is separate from the saving from ranking fewer values.

Run `cargo bench -p arrow --bench sort_kernel --features test_utils -- list`.
Each slice covers 4,096 rows starting halfway through a 262,144-row parent. The compact
twin uses `minify` before timing. `[4]` has four values per row and no nulls. `[0-8]`
uses random lengths with 10% null probabilities for rows and elements.

| Workload | Baseline | Proposed | Change | Variability (per-round change, min to max) |
|---|---|---|---|---|
| `sort sliced list<i64>[0-8] nulls to indices 2^12` | 35.18 ms | 585 us | -98.4% | -99.3% to -98.1% |
| `sort list<i64>[0-8] nulls to indices 2^12` | 523 us | 491 us | -1.6% | -40.3% to +73.5% |
| `sort sliced list<i64>[4] to indices 2^12` | 46.95 ms | 680 us | -98.7% | -99.2% to -98.3% |
| `sort list<i64>[4] to indices 2^12` | 556 us | 522 us | +6.4% | -45.9% to +53.0% |
| `sort sliced list_view<i64>[0-8] nulls to indices 2^12` | 35.96 ms | 408 us | -98.8% | -99.2% to -98.2% |
| `sort list_view<i64>[0-8] nulls to indices 2^12` | 388 us | 409 us | +6.2% | -34.8% to +39.7% |
| `sort sliced list_view<i64>[4] to indices 2^12` | 53.28 ms | 691 us | -98.7% | -99.2% to -98.3% |
| `sort list_view<i64>[4] to indices 2^12` | 452 us | 625 us | +18.3% | -35.3% to +63.4% |

These are ten alternating rounds at `11f2fdb6` with Rust 1.100.1 on a shared x86-64
VM. Each side shows the median of its round medians. Change uses the median paired ratio
and variability shows its range. Every sliced pair improved. The compact timings varied
too much to establish a small difference reliably.

**Costs.** Compact inputs still pay for a child slice, and ListView also pays for the scan
and empty-row checks. For 4,096 unsliced rows of random-length Int64 without nulls,
Cachegrind counted 0.26% more instructions for List and 0.61% more for ListView.
For one presorted value per row the increases were 4.05% and 10.66%. With one codegen unit
the latter rose to 21.08%. One-row sorts took about 20% more instructions. Scattered
views, such as those produced by `take`, may span the full child and save almost nothing.

In a separate ten-pair comparison on `aa1980e4`, 4,096 compact ListView rows
with 2,048 empty positions shuffled among singletons took **24.7% longer**.
With a limit of one, they took **55.7% longer**. Both cases were slower in all ten pairs.
Alternating empty and singleton rows with the same child values gave a 0.6% median
increase without the limit. This penalty could matter in datasets with many irregularly
placed empty lists. Its prevalence is unknown.

# Are these changes tested?

`test_sort_sliced_list` checks the four combinations of descending order and null placement
for a sliced List and two overlapping, out-of-order ListViews. It includes a null row with
hidden values, null elements, empty rows pointing before and after the ranked range, and
a slice containing only an empty row. The baseline passes the same assertions.
The new benchmarks exercise the change in work.

# Are there any significant user-facing changes?

No public API or ordering guarantee changes. Sorting remains unstable. FixedSizeList
already slices its child. Dictionary ranking is outside this change.

# AI usage disclosure

Claude Code helped identify the problem and wrote the initial patch, test and benchmarks.
AI reviewers checked the code against an independent ordering model and tested deliberate
breakages. Codex checked the patch on newer main, analyzed the measurements, added
mixed-row experiments and helped draft the issue and this description.

---

## Owner notes

- State what you personally reviewed, ran and wrote. Only claim actions you completed.
- [Original results](../../benchmarks/candidate/arrow-rs-sort-sliced.md) include both
  instruction profiles. [Follow-up measurements](../../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md)
  include the separate mixed-row experiment. Keep the two environments distinct.
- The checked constructors require every offset and size to be in bounds. Invalid input
  created through unchecked APIs can panic on a malformed null row. See
  [C1](../../reviews/arrow-rs-sort-sliced/SUMMARY.md).
- The benchmark runner can compare against the first commit. See the
  [application instructions](../../implementation/arrow-rs-sort-sliced/README.md).
