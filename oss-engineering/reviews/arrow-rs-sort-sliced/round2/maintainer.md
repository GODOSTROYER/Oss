# Round 2 maintainer review: sliced list sort, version 4

Reviewed: benchmark commit `7271767d` and fix commit `e4a107be`, on upstream main `11f2fdb6`.
I confirmed that the two commits are byte-identical to `0001-bench.diff` and `0002-fix.diff`.
Nothing was posted or pushed.

## Verdict

**Approve.** No defect in either diff. Two P3 items, both about the text that goes with the
change; neither needs a code change.

## Findings

### R2-1 (P3) The accessor change in `sort_list_view` is unexplained, and the draft description contradicts it

- Location: `0002-fix.diff`, `sort_list_view`, the hunk replacing `array.offsets()` / `array.sizes()`
  with `array.value_offsets()` / `array.value_sizes()` (`arrow-ord/src/sort.rs` lines 593-594).
  Text: `pull-requests/arrow-rs-sort-sliced/pr-description-draft.md`, "Without that one call in each
  function the code is the old code; the other changed lines only shift indices."
- Explanation: these two lines are a separate small optimization. They do not shift indices, and
  they are not needed to rank a smaller child. A reviewer will ask why they changed. AGENTS.md asks
  a performance change to say which part produces the gain.
- Evidence: I measured it. On a compact array of 4,096 four-value rows, going back to `offsets()` /
  `sizes()` costs 192.6 instead of 186.6 instructions per row, so the change is justified. It
  recovers part of the cost of the new range pass.
- Recommendation: keep the code. Add one sentence to the description, for example: "`sort_list_view`
  now reads offsets and sizes as slices, which saves about 6 instructions per row and offsets part
  of the new pass." Correct the quoted sentence. No code comment is needed.

### R2-2 (P3) The supporting documents still describe version 3

- Locations:
  - `learning/arrow-rs-sort-sliced-briefing.md`, section 10, explains `let offsets =
    array.offsets();` and `offsets.first()`, and calls `value_offsets()` "the old code". The diff
    has `array.offsets().first()` followed by `array.value_offsets()`.
  - `implementation/arrow-rs-sort-sliced/README.md` calls version 3 (`7d96ae01`) current, has no
    row for version 4, and gives the fix as +82 -7. It is +83 -8.
  - `SUMMARY.md`, "Checks on the revised code", lists results for `7d96ae01`, not `e4a107be`.
  - The draft description says a list view spread over the whole child "is unchanged". Its range is
    unchanged, but it still pays for the range pass, like the compact list views in the bullet above it.
- Explanation: the project expects the submitter to explain every line. The line-by-line
  explanation is of code that is not in the diff.
- Recommendation: update the four places before the owner studies them. Rerun or relabel the
  version 3 checks. The results below cover the main ones for version 4.

## Correctness

By reading:

- `sort_list`: an `OffsetBuffer` is never empty and is non-decreasing, so `last - first` and both
  per-row subtractions cannot underflow. Null rows are inside the range as well.
- `sort_list_view`: every row with a non-zero size contributes to the range, null or not, so
  `offset - min_offset` cannot underflow and `end` stays inside `rank`. Rows of size zero return
  before their offset is used. If all rows are empty the range is `0..0`.
- `offset + size` cannot overflow for a valid array: the constructor uses `checked_add` and bounds
  the sum by the child length. The old code did the same addition for valid rows.
- `sort_to_indices` returns early for zero-length arrays and for `limit == Some(0)`.
- Ranks change in value because fewer elements are ranked, but not in order, so the result is the same.
- A slice of a child with more than `u32::MAX` values used to panic in `primitive_rank`. It now works
  if the visible range is small enough.
- `sort_fixed_size_list` needs no change: slicing a `FixedSizeListArray` slices its child.

By experiment (own program, 200,000 random arrays, 3,200,000 calls): List, LargeList, ListView and
LargeListView; Int32, Boolean, Utf8 and Utf8View children; random null rows with arbitrary content,
all-null, no nulls, all-empty and zero-length arrays; random slices including whole and empty ones;
list views that overlap, share ranges and are out of order; all four option sets; with and without
limit. Every result was checked against a plain comparison of the row values. There were 0 failures,
and the hash of all output indices is the same with and without the fix (`c97de3bfc0c66989`).

Arrays that break the format: a null list view row with offset 1000 and size 5 over a two-element
child, built with `build_unchecked`, sorted before and now panics in `Buffer` slicing. The validated
build rejects the same array. It is not reachable from safe constructors, it is a panic and not
unsound memory access, and the cast and row helpers behave the same way. I would not ask for a change.

## Style

- **Accessor mix in `sort_list`: I would not ask to change it.** The `value_offsets()` line is
  unchanged code, and `arrow-string/src/substring.rs` already combines `value_offsets()` with
  `offsets().first()` / `.last()`. Using `offsets[0]` and `offsets[array.len()]` on the plain slice
  costs the same (173.62 instructions per row either way), so it is only a matter of taste.
- **Comments: both earn their place.** The first says why empty rows are skipped. The second explains
  a line that looks odd. No comment restates the code.
- **Unnecessary lines: none found.** Removing the `0..0` line or the early return for empty rows
  fails the new test.
- **Duplication.** This is another copy of the "smallest offset, largest end" loop, after arrow-cast
  and arrow-row. Sharing it would need new public API across crates, which AGENTS.md discourages.
  Someone may bring it up; I would not hold the change for it.

## Test

Good as it is. It covers both functions, empty and non-empty rows, rebasing, a hidden null row, null
values, the four option sets and the all-empty range. The i64 types share the same generic code and
are covered unsliced by `test_sort_list_arrays`, so leaving them out is right. It passes on the old
code, as expected for a change that keeps results.

I looked for redundancy in `empty_offset in [0, 10]`. Both values are needed: with only 0, replacing
the early return by `saturating_sub(min_offset)` passes all sort tests; with 10 it fails.

| Deliberate breakage | Result |
|---|---|
| remove the `0..0` line | caught |
| early return replaced by `saturating_sub` | caught (only because of offset 10) |
| early return removed | caught |
| `sort_list`: `last` passed as the length | caught |
| `sort_list`: child not sliced, offsets still rebased | caught |
| `sort_list`: start not rebased | caught |
| `sort_list_view`: start not rebased | caught |
| range end ignores the size | caught |
| range start taken from the first row | caught |
| child ranked with the wrong null order | caught |
| empty rows included in the range | not caught: result is still correct, the range is only wider |

## Benchmarks

- Names follow the file (`sort <type>[<len>] nulls to indices 2^12`), and the construction uses the
  existing builders.
- Set-up cost: listing all benchmarks, which runs every set-up, takes about 0.08 s against 0.05 s
  before. Not a concern.
- Eight is acceptable. Two functions times two shapes, each with a compact twin; the twins are what
  shows the cost to arrays that are not sliced. The file goes from 61 to 69 benchmarks.
- The `minify` twins are fair. By reading `minify`, both sides hold the same visible rows and values,
  and the twin's child holds only those. On list views `minify` also sets null rows to offset 0 and
  size 0, which this builder's null rows (size 0) make no real difference to.

Timings from a busy shared machine, two alternating short runs, so good for the order of magnitude
only: sliced cases go from 33-60 ms to 0.47-0.73 ms. The compact cases overlap between the two builds
in these runs, so I draw no conclusion about them from timings. Instruction counts for compact arrays
of 4,096 four-value rows over a sorted child: list 170.5 to 173.6 per row (+1.8%), list view 177.6 to
186.6 per row (+5.1%). That is a fair price, and the draft names it.

## Round 1 findings in version 4

| Id | Holds? | Basis |
|---|---|---|
| M1 / T1 all rows empty | Yes | Removing the line fails the test |
| T2 range end used as length | Yes | That breakage fails the test |
| T3 test too long | Yes | No redundant part found; both empty offsets are needed |
| M2 `first()` / `last()`, naming | Yes | `array.offsets().first()` / `.last()`; `min_offset` / `max_end` match arrow-row |
| M3 constant-length list view benchmark | Yes | The pair is there and runs |
| C1 null rows count towards the range | Yes, accepted | Reproduced; invalid arrays only, see above |
| T4 skipping empty rows is only for speed | Yes, accepted | Same rule as both existing helpers; the comment gives the reason |

## Commands run

| Command | Outcome |
|---|---|
| `git diff` of each commit compared with the two diff files | identical |
| `cargo fmt --all -- --check` | pass |
| `cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings` | pass |
| `cargo test -p arrow-ord --all-features` | 278 unit and 7 doc tests pass |
| New test applied to the benchmark commit, `cargo test -p arrow-ord --all-features --lib test_sort_sliced_list` | pass |
| `cargo +nightly miri test -p arrow-ord --lib test_sort_sliced_list` | pass |
| Own program `h 200000`, built against each commit | 0 failures, same hash |
| Own program `h bad`, built against each commit | sorts before, panics after; validated build rejects the array |
| `mutate.py` (`cargo test ... --lib sort::` per breakage) | table above |
| `variants.py` and `valgrind --tool=callgrind` on `h count list\|view 1\|11` | instruction counts above |
| `cargo bench -p arrow --bench sort_kernel --features test_utils --no-run` on both commits and with main's benchmark file, then the binaries with `--list` and with the filter `list` | figures above |
| `git ls-remote` of upstream main | `1ab61900` |
| `git apply --check` of both diffs on `1ab61900` | applies |

The programs are in `/tmp/claude-0/s/710034618274/scratchpad/r2-maintainer/` (`main.rs`, `mutate.py`,
`variants.py`). That is temporary storage.

## Not run

- Workspace-wide clippy and tests, `typos`, documentation build, minimum Rust version, wasm32 and
  other 32-bit targets, macOS, Windows, aarch64.
- Miri on anything but the new test.
- A quiet-machine benchmark, and the draft's figures for very small arrays.
- A new search for duplicate issues or pull requests.
