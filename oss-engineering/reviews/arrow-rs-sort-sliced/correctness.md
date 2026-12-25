# Correctness review: `sort-sliced-list` (17495e6b on 11f2fdb6)

Lens: incorrect behaviour, hidden assumptions, missing edge cases.
Labels: VERIFIED (I ran it or read it), INFERRED, UNVERIFIED.

## Verdict

No correctness defect found for valid arrays. In 400,000 random arrays the sorted values matched an
independent oracle, and every index vector was byte-identical to the baseline build.
One P3: the list view range also covers null rows, which valid data does not need.

## Finding

### C1 (P3): null list view rows widen the ranked range, and can now panic on out-of-spec input

Where: `arrow-ord/src/sort.rs`, `sort_list_view`, the `for (offset, size) in offsets.iter().zip(sizes.iter())` loop.

The loop takes the range over every non-empty row, null rows included. Null rows never read a rank.

- For valid arrays this is only wasted work: a null row pointing far away enlarges the slice that is
  ranked. Results are correct. INFERRED from the code; I did not measure the cost.
- For arrays that break the format (built through `unsafe` constructors, or from another library through
  FFI, whose import skips validation), a null row with a bad offset or size used to sort correctly and
  now panics. VERIFIED with 50,000 such arrays: 31,579 went from correct to panic, 18,421 stayed correct.
- This is not a contract violation. The Arrow format requires `0 <= offsets[i]` and
  `offsets[i] + size[i] <= child length` for "every list-view value, including null values"
  (columnar format page, read through a page summary). `GenericListViewArray::try_new` and
  `ArrayData` validation both check null rows too. I know of no producer that emits such data (UNVERIFIED).

Suggested correction (optional): take the range over the rows that are ranked.

```rust
for &index in &value_indices {
    let start = offsets[index as usize].as_usize();
    let size = sizes[index as usize].as_usize();
```

VERIFIED on this variant: 0 oracle mismatches in 400,000 arrays, index vectors identical to the baseline,
sort tests pass, and all 50,000 bad-null-row arrays sort correctly again. It indexes through
`value_indices` instead of scanning two slices; I did not measure its speed. Keeping the current loop is defensible.

## What was checked

**1. Can ranking a sub-range change the order?** No counterexample. By reading `rank.rs`: a rank depends on
the rest of the array only through a shift that keeps `<`, `=` and `>` between any two elements, and the null rank
is strictly below or above all value ranks. Byte views can take a different path for a sub-range (collision
sampling), but all three paths compare full values on a key tie. All 4 option sets were run on every
array, with no limit and with a random limit.

**2. List view range.** All the shapes in the task were generated; counts are below. The empty-row guard is
needed: without it, 5,804 of 40,000 arrays panic, and the new unit test fails.

**3. Callers.** `sort`, `sort_limit`, `sort_to_indices`, single-column `lexsort_to_indices` and run-end encoded
arrays with list values (Int16, Int32 and Int64 run ends, sliced) were all run against the oracle.
Multi-column lexsort does not use this code (read). Zero-length arrays return before `sort_list`, so
`offsets[0]` is safe. Unsupported child types still return the error from `rank` (read, not run).

**4. Arithmetic.**
- `usize::MAX` start value: if no row is non-empty, `first.min(last)` gives `0..0`. Correct.
- For valid arrays, `start - first` cannot underflow and `start + size` is at most the child length.
- 32-bit: the new unit test passes under Miri for i686. Offsets above `usize` are truncated as before.
- `primitive_rank` still panics above `u32::MAX` elements, but now counts only the range, so fewer inputs hit it (INFERRED).
- Arrays that break the constructors' contract, 189,475 cases, with and without overflow checks:

| category (overflow checks on) | base correct, fix correct | base correct, fix panic | base panic, fix correct | both panic |
|---|--:|--:|--:|--:|
| view, bad null row | 18,421 | 31,579 | 0 | 0 |
| view, empty row with out-of-range offset | 15,696 | 0 | 34,304 | 0 |
| view, bad valid row | 21,501 | 0 | 2,057 | 26,442 |
| list, bad offsets | 2,685 | 6,726 | 0 | 30,064 |

No case gave silent wrong output in either build. Without overflow checks only the first row differs
(20,621 and 29,379). "Base correct" for lists means that the bad offsets touched only null rows;
such offsets are invalid, so I do not count that change as a finding.

**5. Randomized differential test.** Harness: `/tmp/claude-0/s/710034618274/scratchpad/review-correctness/diff/src/main.rs`.
The same source is built against the fix and against `sort-sliced-list-bench`, with debug assertions and
overflow checks on. The oracle is a plain model of the rows with its own comparator and its own float total order.

- 400,000 arrays: 100,000 each of List, LargeList, ListView, LargeListView; 25,000 for each of 16 child types
  (i32, i64, u8, u64, f32, f64, bool, utf8, largeutf8, binary, inline and long utf8view, long binaryview,
  decimal128, decimal256, month-day-nano interval); 6,250 for each pair.
- 3.2M calls each to `sort_to_indices`, `lexsort_to_indices`, `sort_limit`; 1.6M to `sort`; 800,264 run-end
  encoded rounds. 0 mismatches, 0 panics.
- Index vectors from `sort_to_indices` (plain and run-end encoded), fix against base: 94,774,444 bytes,
  identical (sha256 23a5acb5...). So tie order is unchanged as well.

| coverage | arrays | coverage | arrays |
|---|--:|---|--:|
| zero-length parent | 149,437 | child itself sliced | 138,544 |
| sliced parent, offset > 0 | 141,743 | child nulls only outside range | 75,766 |
| slice of slice | 78,611 | child nulls inside range | 102,970 |
| built with an ArrayData offset | 99,837 | null row with elements | 86,311 |
| all rows null | 49,184 | null view row at the range edge | 35,066 |
| all rows valid and empty | 38,300 | empty view row before / after range | 25,328 / 37,001 |
| every row empty or null | 106,737 | empty view row at child length | 66,874 |
| range starts after 0 | 143,129 | view rows out of order | 49,643 |
| range ends before child end | 109,827 | view rows overlapping | 36,236 |
| run-end encoded | 100,033 | more than 20 rows | 19,191 |

Zero-length parents are 37% of the arrays, so about 250,000 non-empty arrays were compared.

Negative controls: sorting with the wrong options gives 7,268 mismatches in 20,000 arrays. Source mutants, 40,000 arrays each:

| mutant | harness | new unit test |
|---|---|---|
| view child cut one element early | 2,745 mismatches | fails |
| list child cut one element early | 2,976 mismatches | fails |
| no empty-row guard | 5,804 panics | fails |
| empty rows included in the range | no difference (still correct, wider range) | passes |

The new test also passes on the baseline code, as expected for a change that keeps behaviour.
All 278 `arrow-ord` unit tests pass on the branch.

**6. Miri.** Passed, on x86_64 and i686: `cargo miri test -p arrow-ord --lib test_sort_sliced_list` with nightly
1.103.0 (33686a574) and CI's `MIRIFLAGS`. Two differences from CI: `cargo miri test` instead of
`cargo miri nextest run` (nextest is not installed), and only this test, without `--features ffi`.
My first try used the shared `/root/.rustup` and collided with another agent's nightly install; I moved to a
private toolchain in my scratch directory. The shared nightly was briefly unusable; it now has all its
components and `rustc +nightly -V` works.

## Compared with investigations/.../repro/REPORT.md (read after forming the view above)

No disagreement on results. Its argument uses the span of the valid rows, while the code uses all non-empty
rows; that is C1. Its open question about tie order is settled for these inputs: baseline and fix give identical indices.

## Not checked

- Children with more than `u32::MAX` elements.
- Performance, including the extra pass over offsets and sizes for unsliced list views.
- Float16, date, time, timestamp and duration, Decimal32/64, the other interval units, LargeBinary, inline
  BinaryView, and the remaining integer widths as child types. They use the same generic code (INFERRED).
- Real arrays from other libraries through FFI.
- The full workspace test suite, clippy and fmt.

My worktrees are `/home/user/upstream/arrow-rs-wt/review-correctness` and `review-correctness-base`, both clean.
