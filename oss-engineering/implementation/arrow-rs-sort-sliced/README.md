# Patch: sort sliced List and ListView arrays without ranking the parent's child

Private working copy. Nothing here has been pushed or posted anywhere.

- Target: `apache/arrow-rs`, main at `11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a`.
  Both diffs (this version) also apply cleanly to `1ab61900` (upstream main on 2026-12-25,
  06:53 UTC), and formatting, clippy, the arrow-ord tests and the benchmark build pass there:
  `../../reviews/arrow-rs-sort-sliced/round2/checks.md`. Repeat the check on the day you submit.
- `0001-bench.diff`: eight benchmarks in `arrow/benches/sort_kernel.rs` (+47 −2).
- `0002-fix.diff`: the change and one test in `arrow-ord/src/sort.rs` (+83 −8; 26 added lines of
  code, the rest is the test).
- No public API change, no `unsafe`, no new dependency.

The local commits that produced these diffs (`7271767d`, `e4a107be` in a scratch clone) were made by
an AI agent and carry its attribution lines. They are not meant to be pushed. Make the two commits
yourself from the diffs.

## Apply

```bash
git clone https://github.com/<your-fork>/arrow-rs.git && cd arrow-rs
git remote add upstream https://github.com/apache/arrow-rs.git && git fetch upstream
git checkout -b sort-sliced-list upstream/main
git apply --3way /path/to/0001-bench.diff
git commit -am "bench(arrow): add sliced list benchmarks to sort_kernel"
git apply --3way /path/to/0002-fix.diff
git commit -am "perf(arrow-ord): rank only the visible child values when sorting lists"
```

arrow-rs merges a pull request as one squashed commit titled with the pull request title, so the
title matters more than these messages. Keeping the benchmark as the first commit lets the
project's benchmark runner use it as the baseline (see below).

## Proposed commit messages

Write them in your own words; these say what each commit does.

```
bench(arrow): add sliced list benchmarks to sort_kernel

Sort a 2^12-row slice of a 2^18-row list and list view of Int64, with
constant-length rows and with random-length rows and nulls. Each case
has a twin that sorts the same rows as a compact array.
```

```
perf(arrow-ord): rank only the visible child values when sorting lists

sort_list and sort_list_view ranked array.values(). For a sliced array
that is the whole child of the array it was sliced from, so each call
sorted values the slice cannot see.

Rank the child range the rows use and shift the row ranges by its
start. For a list that range is first offset..last offset. For a list
view it runs from the smallest offset to the largest end of the rows
that are not empty; empty rows are skipped because their offsets can
point anywhere in the child.
```

## Checks to run yourself before submitting

These are the project's own commands (CONTRIBUTING.md and the CI workflows). Results from this
workspace are in `../../reviews/arrow-rs-sort-sliced/SUMMARY.md`; they do not replace your own run.

```bash
cargo fmt --all -- --check
cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings
cargo clippy -p arrow --all-targets --all-features -- -D warnings
cargo test -p arrow-ord --all-features
typos --config typos.toml          # cargo install typos-cli, or pip install typos
```

The one new test:

```bash
cargo test -p arrow-ord --lib test_sort_sliced_list
```

## Benchmarks

```bash
cargo bench -p arrow --bench sort_kernel --features test_utils -- 'list'
```

This runs the eight new cases and the older list cases. To compare before and after on your
machine with criterion's own baseline support:

```bash
git checkout <benchmark commit>
cargo bench -p arrow --bench sort_kernel --features test_utils -- 'list' --save-baseline before
git checkout sort-sliced-list
cargo bench -p arrow --bench sort_kernel --features test_utils -- 'list' --baseline before
```

How the numbers in this workspace were produced (alternating runs, ten rounds, raw data kept) is
in `../../benchmarks/candidate/arrow-rs-sort-sliced.md`.

On the pull request, a maintainer (or you, if the bot accepts it from contributors) can ask the
project's benchmark runner to compare against the first commit:

```
run benchmark sort_kernel
baseline:
  ref: <SHA of your benchmark commit>
```

## What changed, in one paragraph

`sort_list` now takes the first and last offset of the array, ranks
`values.slice(first, last - first)`, and subtracts `first` from each row's bounds.
`sort_list_view` makes one pass over offsets and sizes to find the smallest offset and largest end
among rows that are not empty, ranks that range, and subtracts the smallest offset from each row's
start; empty rows get an empty slice without their offset being used. It also reads offsets and
sizes as plain slices (`value_offsets()`, `value_sizes()`), a small separate saving. The line-by-line
explanation and the reasoning for each choice are in `../../learning/arrow-rs-sort-sliced-briefing.md`.

## History of this patch

| Version | Change | Why |
|---|---|---|
| 1 (`impl-a`, 6555e384) | Range over valid rows only, generic test over i32 and i64 with a limit loop | First implementation |
| 2 (17495e6b) | List view range over all rows that are not empty, read straight from the offsets and sizes buffers | About a third fewer extra instructions per row on unsliced list views; same rule as `list_view_visible_values` in arrow-cast |
| 3 (7d96ae01) | `offsets.first()` / `offsets.last()`; names `min_offset` / `max_end`; test shortened to i32 without the limit loop, with a case for a slice of only an empty row and a child that ends right after the slice; a constant-length list view benchmark pair | Independent review findings M1, M2, M3, T1, T2, T3 (`../../reviews/arrow-rs-sort-sliced/`) |
| 4 (e4a107be, current) | Rows are indexed through plain slices: `sort_list` keeps the old `value_offsets()` line and takes `first` / `last` from `array.offsets()`; `sort_list_view` uses `value_offsets()` / `value_sizes()` | Indexing through the buffer wrappers cost 3 (list) and 6 (list view) more instructions per row in the default build profile. Found while measuring version 3 (`../../benchmarks/candidate/arrow-rs-sort-sliced.md`, section 3) |

Considered after version 4 and not done (`../../reviews/arrow-rs-sort-sliced/round2/`):

- Holding the ranks as a slice in a `move` closure (finding F1). It removes the remaining 3
  instructions per list row in the default profile, and nothing with one codegen unit. The
  form would need explaining and nothing else in the file uses it.
- Not slicing the child when the range already covers it. It saves about 340 instructions per
  call, visible only on arrays of a few rows, for 7 more lines and a second code path.
- Counting empty list view rows into the range. Shorter, but one empty row with offset 0 in a
  slice brings back the whole problem.
- A test with an empty child (finding DT1). The randomized tests cover it and the project asks
  for few tests.
