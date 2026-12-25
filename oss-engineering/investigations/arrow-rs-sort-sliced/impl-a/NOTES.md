# Option A: rank only the referenced child range

- Worktree `/home/user/upstream/arrow-rs-wt/impl-a`, branch `sort-sliced-list-a`
- Commit `6555e384` on top of the benchmark commit `0cd6cf5e`: `perf(arrow-ord): rank only the referenced child range when sorting lists`
- One file, `arrow-ord/src/sort.rs`: about 20 added lines of code, the rest is one test. Diff without commit message: `0002-fix.diff`
- No public API change, no `unsafe`, `sort_dictionary` and `sort_fixed_size_list` untouched

**For the lead: the local commit message has `Co-Authored-By` and `Claude-Session` trailers, although the
task asked for none.** This session's attribution setting requires them unless the user's own instructions
say otherwise, and I found none. The diff file has no message, so the human can commit it in their own words.

## What changed

`sort_list`: the range is `offsets[0]..offsets[len]`. List offsets never decrease, so every row is inside it.
Null rows that hide elements inside the slice are still ranked, as before.

`sort_list_view`: one pass over the valid rows takes the smallest start and largest end of the **non-empty** rows.

- Out of order and overlapping rows need nothing special: every non-empty row is inside min start..max end.
- Null rows are not in `value_indices`, so they neither widen the range nor get read.
- Empty valid rows are left out of the range and get an empty rank slice without using their offset. The offset
  can be anywhere in `0..=child length`, so rebasing it could underflow or start past the end.
- The simpler choice is to count empty rows in the range, which needs no special case. I rejected it: the
  ListView example in the Arrow format spec (docs/source/format/Columnar.rst, "ListView Layout") gives its empty
  row offset 0. One such row would stretch the range back to the start of the parent's child and lose the gain.
- If no row has elements, `first.min(last)` gives the range `0..0`.

A ListView whose rows are spread over the whole child gains nothing (see the table). That is Option B's case.

## Validation

All with `CARGO_BUILD_JOBS=2`, toolchain 1.100.1.

| check | result |
|---|---|
| `cargo test -p arrow-ord` | pass: 278 unit, 7 doc |
| `cargo test -p arrow-ord --all-features` | pass: 278 unit, 7 doc |
| `cargo fmt --all -- --check` | pass |
| `cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings` | pass |
| `typos --config typos.toml` | pass, typos-cli 1.53.0 from PyPI, installed in the scratch directory only |
| Miri, workspace-wide tests and clippy | NOT RUN |

### Test

`test_sort_sliced_list` runs i32 and i64 offsets over a sliced List and two sliced ListViews. It covers child
nulls, a null row hiding elements, all four option combinations, a limit, a slice with no elements, and (views)
out-of-order and overlapping rows with an empty row pointing before or after the range. Expected indices are
written out; no rows tie. It is small and is not excluded from Miri.

I broke the code in 11 ways and the test failed each time (`results/mutate.log`), then restored it. My first
version of the test data missed one: List range starting at child 0 with offsets still rebased. That bug returns
wrong results without a panic. I changed the data and reran all 11.

A range that is too wide is still correct, so no test catches it. Only the benchmark would show it.

### Differential check (`differential/`)

`cargo run --release -- [cases] [seed]` in `differential/`. Set `CARGO_TARGET_DIR` to keep build output elsewhere.
It builds random parents from Rust values, slices them (sometimes twice), and compares with an oracle that sorts
those values and never reads the Arrow array. It checks that indices are unique, in range and of the right count,
and that the values at each position match.

200,000 arrays (seeds 1 to 4, 50,000 each) x 4 options x with and without limit = 1,600,000 sorts: **0 failures**.
Children: Int64, Int64 with ties, Float64 with NaN and signed zero, Boolean, Utf8, Utf8View. Per 50,000 arrays
(seed 1): 13,680 with a null row hiding elements, 12,762 with a visible null element, 2,142 / 1,982 views with
an empty row before / after the range, 3,920 out of order, 2,177 overlapping, 13,853 with no elements, 15,999
zero-length slices.

Negative controls: List range starting at child 0 failed on 5,229 of 50,000 arrays; indexing empty ListView rows
by offset failed on 6,057.

## Bytes allocated (deterministic)

`differential/alloc_compare.sh <scratch dir>`; Int64 child, list lengths 0 to 8, no nulls.

| input | before | after |
|---|--:|--:|
| List, 2^12 rows of 2^18 | 21,138,988 | 462,240 |
| ListView, 2^12 rows of 2^18 | 21,138,988 | 462,240 |
| same, empty rows at offset 0 | 21,138,988 | 462,240 |
| ListView, 2^12 rows spread over the child | 21,138,988 | 21,133,980 |
| List or ListView, unsliced 2^18 | 29,396,524 | 29,396,636 |

One more allocation per call (6 to 7): the sliced child array, 112 bytes.

## Benchmarks (INDICATIVE, shared machine)

`sort_kernel` with the filter `list`, criterion point estimates. Two before/after pairs, run in the order
before, after, after, before. Logs in `results/`.

| id | before | after |
|---|---|---|
| `sort sliced list<i64>[4]` | 48.6 / 43.2 ms | 470 / 566 us |
| `sort sliced list<i64>[0-8] nulls` | 36.6 / 36.2 ms | 439 / 394 us |
| `sort sliced list_view<i64>[0-8] nulls` | 42.6 / 36.9 ms | 423 / 395 us |
| `sort list<i64>[4]` | 581 / 456 us | 505 / 457 us |
| `sort list<i64>[0-8] nulls` | 442 / 450 us | 427 / 390 us |
| `sort list_view<i64>[0-8] nulls` | 402 / 395 us | 435 / 402 us |

These six are all the benchmarks that reach this code. The list columns in `lexsort.rs` are in multi-column sorts,
which compare rows directly.

## What gets slower (INDICATIVE)

ListViews that are not slices, or whose range is most of the child, pay for the extra pass and get nothing back.

- `sort list_view<i64>[0-8] nulls` (2^12 rows): about **5% slower**. Two rounds of six alternating runs gave
  median ratios of 1.051 and 1.047.
- Unsliced 2^18 rows, cheap sorts: `ListView<bool>[1]` **9 to 17% slower** by median over three rounds (about 3.6 to 4.0 ms).
  ListViews with only empty rows: best time 13 to 18% slower (0.1 to 0.2 ms), but the medians went both ways.
- Unsliced 2^18 rows of `ListView<i64>[0-8]`: between 3% faster and 2% slower by median, within noise.
- Compact List: `sort list<i64>[4]` and `[0-8] nulls` at 2^12 rows gave median ratios of 1.016 to 1.024. List has no
  extra pass, so I cannot explain this; it could be noise or code layout. Unsliced List at 2^18 showed no slowdown.

DESIGN.md asks for no slowdown on unsliced input beyond noise. **Compact ListView does not meet that.**

I tried two variants to remove the cost, and neither helped, so the committed version stays:
selecting start 0 for empty rows instead of returning early, and a branch-free pass over all offsets and sizes.

`differential/src/bin/unsliced.rs` and `compact.rs` are the timing harnesses for this section. Results from the
six-run comparison are in `results/unsliced-and-compact.txt`; "variant-select" there is the first variant.

## Open questions

1. Is about 5% on compact ListViews acceptable for the gain on slices? It should be named in the PR text and
   remeasured on a quiet machine.
2. If not, ListView could be left out of this change. List and LargeList need no extra pass.
