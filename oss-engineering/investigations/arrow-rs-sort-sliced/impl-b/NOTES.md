# impl-b: rank only the referenced child values in list sorts

- Worktree `/home/user/upstream/arrow-rs-wt/impl-b`, branch `sort-sliced-list-b`
- Commit `5acd094b` on top of the benchmark commit `0cd6cf5e`; diff in `0002-fix.diff`
- Only `arrow-ord/src/sort.rs`: about +46 -10 in the kernel, +76 -1 in tests. No new public API, no `unsafe`.
- **The local commit message has `Co-Authored-By` and `Claude-Session` trailers**, although the task asked
  for none: this session's attribution setting adds them and I found no user instruction that turns them
  off. The diff file has no commit message, so the contributor can commit under their own wording.

All times are INDICATIVE ONLY (shared 4-vCPU machine). Byte counts are deterministic.

## Design

`sort_list` (List, LargeList): slice the child to `offsets[0]..offsets[len]`, rank that, rebase the offsets.

`sort_list_view` (ListView, LargeListView):
1. One pass over the valid, non-empty rows gives the lowest start, the highest end and the number of values used.
2. Slice the child to that span and rank it.
3. If the rows use less than half of the span, first set the other values to null with
   `arrow_select::nullif::nullif`. `rank` does not sort nulls, and no row reads the rank of a masked value.
   Not done for Boolean children, whose rank counts instead of sorting.
4. Empty rows get an empty rank slice without using their offset, which can lie outside the span.

Masking cannot change a result: it only removes values that no valid row references, and a referenced null
still shares the one null rank, which sorts before or after every valid rank as before.

`sort_dictionary` and `sort_fixed_size_list` are unchanged.

## How the same problem was fixed elsewhere (VERIFIED by reading)

| place | List | ListView |
|---|---|---|
| `arrow-row/src/lib.rs:826` (RowConverter) | slice `first_offset..last_offset` | `compute_list_view_bounds` (`:630`): min start / max end of non-empty rows |
| `arrow-cast/src/cast/list.rs:358, 372` (#11359, merged 2026-10-04) | `list_visible_values` | `list_view_visible_values`: same span, empty rows get offset 0 |
| `arrow-select/src/concat.rs:196` | `list_has_slices`, then the same slice | not handled, concatenates whole children |

The accepted idiom is the span. All these helpers are private to crates arrow-ord does not depend on, so it
is written inline here. #11359's description accepts that a ListView span may include unused values. I saw
that page only through a summary, which showed no inline review comments.

The one reachable public helper that compacts a list is `arrow_select::minify::minify`. Rejected, see below.

## Is a span enough for a sparse ListView? No (MEASURED, `strategies.md`)

`take` and `filter` of a ListView keep the whole child (`take.rs:1474`, `filter.rs:1305`), so this is the
normal output of those kernels. Strategies were applied to the input of the UNMODIFIED kernel.
Parent of 2^18 rows, 0 to 7 values each. Cells: child values ranked / KiB allocated / time in us.

| input | whole child | span | minify | gather (`take`) | mask (`nullif`) |
|---|--:|--:|--:|--:|--:|
| ListView<i64> take 1/4 | 917876 / 19975 / 36307 | 917861 / 22023 / 37433 | 202802 / 12510 / 14107 | 228876 / 12272 / 10826 | 202802 / 18146 / 12168 |
| ListView<i64> take 1/64 | 917876 / 18055 / 34210 | 917697 / 18180 / 32522 | 13988 / 826 / 631 | 14092 / 760 / 477 | 13988 / 4705 / 895 |
| ListView<LargeUtf8, 1 KiB strings> take 1/4 (2^16 rows) | 229379 / 6784 / 49787 | 229274 / 7293 / 47915 | 50328 / 53839 / 17443 | 57328 / 60848 / 37131 | 50328 / 5560 / 7273 |
| List<LargeUtf8, 1 KiB strings> unsliced, 16384 rows | 57447 / 2082 / 6667 | 57447 / 2595 / 6596 | 57447 / 59979 / 24810 | 57447 / 60971 / 24261 | 57447 / 3122 / 6781 |

- The span does nothing for `take` or `filter` output.
- `minify` and `gather` copy string bytes: 29x the memory of today for the unsliced list above. `gather` also repeats the bytes
  of rows that appear more than once (a join fan-out), which could overflow i32 offsets where today's code
  works (INFERRED, not run).
- The mask copies no values, needs no new offsets and counts shared values once. Its cost is still linear in the
  span: about 4 bytes and 0.4 ns per value, against about 20 bytes and 37 ns for ranking an i64. So `take`
  of 1/256 improves about 90x, not 360x as with `gather`.
- "Less than half" is where the mask was never slower for sorted child types.

## Do null List rows hiding values matter? Not enough (MEASURED)

An earlier version (`rejected-shared-helper/`) sent List through the same pass and mask. On an unsliced List<i64> of
16,384 rows it took 90% null rows from 1380 to 200 us and 60% from 1528 to 890 us. But:
- it made full lists with cheap children slower, for example sorted i64 of length 1 at 4,096 rows: 14.8 to 20.6 us;
- the hidden values are inside the slice, so the cost does not grow with the parent, and it is not worse than today;
- `take`, `filter` and `cast` were not seen to produce that shape; it comes from masking such as `nullif` (INFERRED).

So it is left out of `sort_list`. ListView skips null rows at no extra cost.

That version also masked Boolean children, up to 2x slower (848 to 1668 us). That is why the final code excludes them.

## Results

Deterministic: bytes allocated by one `sort_to_indices` call (`check/src/bin/measure.rs`, full table in `measure.md`).

| input | bytes before | bytes after | ratio | us before / after |
|---|--:|--:|--:|--:|
| List<i64>, 4096-row slice of 2^18 | 18,488,648 | 411,260 | 0.022 | 33335 / 391 |
| ListView<i64>, same slice | 18,488,648 | 411,260 | 0.022 | 33439 / 404 |
| List<utf8>, same slice | 25,792,288 | 531,160 | 0.021 | 118787 / 765 |
| List<utf8view>, same slice | 33,145,936 | 642,744 | 0.019 | 61040 / 632 |
| List<bool>, same slice | 3,808,960 | 188,692 | 0.050 | 1070 / 263 |
| ListView<i64> take 1/3 | 21,153,768 | 15,086,120 | 0.713 | 39511 / 15753 |
| ListView<i64> take 1/16 | 18,881,864 | 6,522,176 | 0.345 | 34973 / 2948 |
| ListView<i64> take 1/64 | 18,488,648 | 4,553,496 | 0.246 | 34113 / 897 |
| ListView<utf8> take 1/64 | 25,792,288 | 4,811,768 | 0.187 | 126398 / 1542 |

Criterion, `sort_kernel -- 'list'`, saved baseline then this commit (`criterion-before.txt`, `criterion-after.txt`):

| benchmark | before | after |
|---|--:|--:|
| sort sliced list<i64>[4] to indices 2^12 | 44.75 ms | 455 us |
| sort sliced list<i64>[0-8] nulls to indices 2^12 | 36.12 ms | 420 us |
| sort sliced list_view<i64>[0-8] nulls to indices 2^12 | 35.91 ms | 423 us |
| sort list<i64>[4] to indices 2^12 | 499 us | 446 us |
| sort list<i64>[0-8] nulls to indices 2^12 | 379 us | 410 us (criterion: +5.9%) |
| sort list_view<i64>[0-8] nulls to indices 2^12 | 389 us | 395 us (criterion: +2.1%) |

The controls were repeated 4 times, alternating saved binaries (`criterion-controls-abab.txt`). Median before and after:
`list[4]` 451 / 443 us, `list[0-8] nulls` 386 / 391 us, `list_view[0-8] nulls` 389 / 400 us (+3%).
There were no list benchmarks in `sort_kernel` before the benchmark commit. `lexsort.rs` has list columns only in
multi-column sorts, which use comparators and not this code, so I did not run it.

### What gets slower

- Every call: one `slice` of the child, 104 to 136 more bytes and about 0.07 us. Lists of 1 row go from about 0.16 to 0.23 us.
- Full ListViews: one more pass, about 1.3 ns per row. Worst shape is one-value rows whose child is already sorted or
  constant: 4,096 rows 16.1 to 21.5 us, 65,536 rows 345 to 431 us. With random i64 children, about 3%.
- `ListView` of utf8 or utf8view just under half used (`take 1/2`): 11 to 12% more bytes, but less than half the time.
- Full List from 4,096 rows up: not measurable (about 14% for 64 one-value sorted rows). Unmodified code timed twice differed by 8 to 12% in that run
  (`full/`, `full.md`; the first `before` run had a faster clock, so its i64 and constant rows overstate the difference).

## Checks

- Differential oracle (`check/src/bin/oracle.rs`), which sorts Rust values and never reads Arrow buffers: 300,000 random cases,
  slice and parent, 4 option sets, 0 failures (`oracle.txt`). It includes 20,729 slices using less than half of their span and 34,939 with
  a valid empty row outside the span. The kernel code did not change after that run, only test data.
  It also passes on unmodified code (40,000 cases), and three broken kernels each failed within 5,000 cases.
- Mutations (`mutations.txt`, `check/mutate.py`): 10 of 10 wrong-arithmetic changes fail `test_sort_sliced_list`; 7 of them are
  caught by no other test. Two further changes only make the kernel slower (`first = 0`, never mask) and pass, as output tests cannot see them.
- `cargo test -p arrow-ord`: 278 unit and 7 doc tests pass, same with `--all-features`. `fmt` and `clippy` (`-D warnings`) pass.
- `typos` 1.53.0 passes (not installed; run from a temporary Python venv).
- Not run: Miri, `cargo test --workspace`.

## Open questions

1. The mask is about 9 of the added lines. A maintainer may prefer the span alone, as in arrow-row and arrow-cast.
   It can be removed without touching the rest, but `take` or `filter` of a ListView then stays as slow as today.
2. The benchmark commit has no sparse ListView case. If the mask stays, it needs one, such as `take` of 2^12 random rows from the 2^18-row parent.
3. The slice alone changes no output, so nothing but the benchmark guards the speedup.

## Reproduce

    cd check/before && CARGO_BUILD_JOBS=2 cargo +1.100.1 build --release   # benchmark commit worktree
    cd check/after  && CARGO_BUILD_JOBS=2 cargo +1.100.1 build --release   # this worktree
    ./target/release/strategies      # in before
    ./target/release/oracle 300000   # in after
    ./target/release/measure "<"     # in both, then python3 check/compare.py <dir of outputs>
