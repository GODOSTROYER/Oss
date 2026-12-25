# Test review of `sort-sliced-list` (mutation testing)

Reviewed: branch `sort-sliced-list` at 17495e6b, on main 11f2fdb6. Lens: missing tests and unnecessary tests.

## Result

No wrong result found in the fix itself. The new test is needed: 17 of the 54 mutants are caught only by it.
It has two real gaps, and it is about twice as long as it needs to be.
The replacement at the end closes both gaps in 33 lines instead of 67.

54 mutants, all compiled. 38 were caught, 16 survived. Of the 16 survivors, 2 are real gaps (V7, L13) and 14 return correct results (ranking a wider or tighter range than the branch does).

## Findings

### T1 (P2) The all-rows-empty case of `sort_list_view` is not tested

- Where: `arrow-ord/src/sort.rs`, `test_sort_sliced_list_arrays`, the "Only a null row and an empty row" block (`parent.slice(2, 2)`). Code left uncovered: `let first = first.min(last);` in `sort_list_view`.
- What is wrong: in the list-view parents the null row has size 2 (`to_offsets(&[2, 1, 2, 0, ...])`), so that slice is not all empty and `first` never stays at `usize::MAX`. No other test reaches the case either.
- Evidence, VERIFIED: with the line deleted (V7), all 44 tests selected by `cargo test -p arrow-ord --lib sort` pass, but sorting any list view with only empty rows panics: "attempt to subtract with overflow" in debug, "offset overflow" in release.
- Smallest input that catches it: `sort_to_indices(&parent.slice(3, 1), None, None)` on the existing list-view parents, expected `[0]`.
- Correction: replace the `slice(2, 2)` block with a slice holding only the empty row.

### T2 (P3) Passing the end as the slice length in `sort_list` is not caught

- Where: same test, the list parent; code `array.values().slice(first, last - first)` in `sort_list`.
- What is wrong: the slice has first = 2 and last = 9 and the child has 11 values, so `slice(2, 9)` just fits.
- Evidence, VERIFIED: mutant `slice(first, last)` (L13) passes every test. It panics when `first + last` exceeds the child length, which is any slice far enough into its parent. The same mistake in `sort_list_view` (V17) is caught.
- Correction: one fewer child value after the slice (last parent row of length 1). No extra test.

### T3 (P3) The test is longer than the change needs

- Where: `test_sort_sliced_list_arrays` and `test_sort_sliced_list`, 67 lines.
- Evidence, VERIFIED by running reduced copies of the test against the mutants:
  - `i64` instantiation: with `i32` only, exactly the same mutants are caught. `test_sort_list_arrays` already covers the large types. Dropping it removes the generic and the `to_offsets` closure.
  - `limit` loop: catches nothing extra. The change does not touch limit handling.
  - Four option combinations: one combination catches the same range mutants. See the trade-off below.
  - Null rows and null elements: not needed for any range mutant.
  - Overlapping rows: not needed for any mutant.
  - Both `empty_offset` values ARE needed: with only 0, mutants V30 and V31 survive (a `saturating_sub` instead of the early return; an early return only for rows before the range).
- Trade-off: the current test is the only one that catches a list view ranking its child with default options (V34). No older test sorts a list view with a non-default child null order (`test_sort_list_of_booleans` covers lists, not list views). That gap predates this change and the change does not alter option handling, so I would not carry the loop for it. A maintainer could reasonably prefer to keep it. If the authors want to keep it, use the minimal correction under "Alternative".
- Existing helper: `test_sort_list_arrays` cannot be used. It sorts whole arrays built with `from_iter_primitive`, whose offsets start at 0 and whose list-view rows are always in order. Extending it would change existing tests.

### T4 (P3, optional) The empty-row handling in `sort_list_view` is only a performance choice, and nothing shows its gain

- Where: `sort_list_view`: the `size != 0` guard, `first.min(last)`, and the `size == 0` early return.
- Evidence, VERIFIED: removing all three together (V35) passes every test, including 40,000 random cases. Without them an empty row's offset simply widens the range, and offsets are at most the child length. The list-view benchmark is built with `from_iter_primitive`, where an empty row's offset is the current end of the child, so it never shows the guard helping.
- INFERRED: the guard does help real slices whose empty or null rows carry offset 0. I did not measure that or check how common it is.
- Correction: either keep it and be ready to give that reason in the pull request, or drop the three pieces. AGENTS.md asks for "the smallest change that keeps the gain". If they are dropped, T1 disappears.

## Answers to the other questions

- Passes on the baseline: yes. VERIFIED for the current and the proposed test with the `sort.rs` implementation from `sort-sliced-list-bench` (44 passed each).
- `#[cfg_attr(miri, ignore)]`: not needed. VERIFIED: both versions pass under Miri (nightly 1.103, flags from `.github/workflows/miri.sh`), 5 s for the current test and under 1 s for the proposed one (indicative, shared machine). The attribute on `test_sort_list` says "Unsupported inline assembly"; INFERRED that this comes from its `Float16` case. The new test uses only `Int32`.
- Pre-existing tests: none changed. VERIFIED: the only removed line in the test module is the `use arrow_buffer::...` import, which gains `OffsetBuffer`.
- Random check of the fix, VERIFIED: 40,000 random lists and list views (i32 and i64 offsets; Int32, Boolean, Utf8, short and long Utf8View children; children that are themselves sliced; random nulls, options and slices). Each result was a permutation and in order according to `make_comparator`. This was review-only and I do not suggest adding it.

## Mutants

L = `sort_list`, V = `sort_list_view`. Command for each: `cargo test -p arrow-ord --lib sort`. V30 to V35, L18 and L19 were added after the first pass. All were also run against the proposed test except V35.

| Id | Mutant | Failing tests on the branch | Survivor verdict | With proposed test |
|---|---|---|---|---|
| L1 | range start 0 instead of offsets[0] (rebased by 0) | **none, survives** | performance only | survives |
| L2 | range start offsets[1] | `sort_list_equal`, `test_sort_list`, `test_sort_list_of_booleans`, `test_sort_sliced_list` |  | caught |
| L3 | range start off by one (+1) | `sort_list_equal`, `test_sort_list`, `test_sort_list_of_booleans`, `test_sort_sliced_list` |  | caught |
| L4 | range start off by one (saturating -1) | **none, survives** | performance only | survives |
| L5 | range end offsets[len-1] (last row dropped) | `sort_list_equal`, `test_sort_list`, `test_sort_list_of_booleans`, `test_sort_sliced_list` |  | caught |
| L6 | range end = whole child length | **none, survives** | performance only | survives |
| L7 | range end - 1 | `sort_list_equal`, `test_sort_list`, `test_sort_list_of_booleans`, `test_sort_sliced_list` |  | caught |
| L8 | range end + 1 | `sort_list_equal`, `test_sort_list`, `test_sort_list_of_booleans` |  | caught |
| L9 | rank whole child but still rebase | `test_sort_sliced_list` |  | caught |
| L10 | no rebase of start and end | `test_sort_sliced_list` |  | caught |
| L11 | no rebase of start only | `test_sort_sliced_list` |  | caught |
| L12 | no rebase of end only | `test_sort_sliced_list` |  | caught |
| L13 | slice(first, last) (end passed as length) | **none, survives** | REAL GAP (panic) | caught |
| L14 | slice(0, last - first) (right length, wrong start) | `test_sort_sliced_list` |  | caught |
| L15 | range from first and last VALID row | **none, survives** | equivalent (tighter range) | survives |
| L16 | revert to ranking the whole child (baseline) | **none, survives** | baseline behaviour, performance only | survives |
| L17 | range uses value_indices.len() instead of array.len() | `test_sort_list`, `test_sort_list_of_booleans`, `test_sort_sliced_list` |  | caught |
| L18 | first and last swapped | `sort_list_equal`, `test_sort_list`, `test_sort_list_of_booleans`, `test_sort_sliced_list` |  | caught |
| L19 | child ranked with default options | `test_sort_list_of_booleans`, `test_sort_sliced_list` |  | caught |
| V1 | range start from first row only (offsets[0]) | `test_sort_sliced_list` |  | caught |
| V2 | range end from last row only | `test_sort_sliced_list` |  | caught |
| V3 | range start from last non-empty row (no min) | `test_sort_list`, `test_sort_sliced_list` |  | caught |
| V4 | no size != 0 guard in range loop | **none, survives** | performance only | survives |
| V5 | no empty-row early return in map | `test_sort_sliced_list` |  | caught |
| V6 | V4+V5 together (no empty-row handling) | **none, survives** | performance only | survives |
| V7 | no first.min(last) for all-empty | **none, survives** | REAL GAP (panic) | caught |
| V8 | range end ignores size | `test_sort_list`, `test_sort_sliced_list` |  | caught |
| V9 | min and max swapped | `test_sort_list`, `test_sort_sliced_list` |  | caught |
| V10 | range end - 1 | `test_sort_list`, `test_sort_sliced_list` |  | caught |
| V11 | range end + 1 | `test_sort_list` |  | caught |
| V12 | range start + 1 | `test_sort_list` |  | caught |
| V13 | range start - 1 (saturating) | **none, survives** | performance only | survives |
| V14 | rank whole child but still rebase | `test_sort_sliced_list` |  | caught |
| V15 | no rebase | `test_sort_sliced_list` |  | caught |
| V16 | range start 0 (first forced to 0) | **none, survives** | performance only | survives |
| V17 | slice(first, last) | `test_sort_sliced_list` |  | caught |
| V18 | slice(0, last - first) | `test_sort_sliced_list` |  | caught |
| V19 | guard size > 1 (single-element rows missed) | `test_sort_list`, `test_sort_sliced_list` |  | caught |
| V20 | empty return for size <= 1 | `test_sort_list`, `test_sort_sliced_list` |  | caught |
| V21 | range loop skips the first row | `test_sort_list`, `test_sort_sliced_list` |  | caught |
| V22 | range loop skips the last row | `test_sort_list` |  | caught |
| V23 | range over valid rows only | **none, survives** | equivalent (tighter range) | survives |
| V24 | empty rows compare as the whole range | `test_sort_sliced_list` |  | caught |
| V25 | range indexes offsets by position in value_indices (0..valid count) | `test_sort_list` |  | caught |
| V26 | revert to ranking the whole child (baseline) | **none, survives** | baseline behaviour, performance only | survives |
| V27 | end not derived from rebased start (end = offset + size) | `test_sort_sliced_list` |  | caught |
| V28 | size guard applied to max only (min sees empty rows) | **none, survives** | performance only | survives |
| V29 | size guard applied to min only (max sees empty rows) | **none, survives** | performance only | survives |
| V30 | saturating_sub instead of the empty-row early return | `test_sort_sliced_list` |  | caught |
| V31 | early return only if the empty row lies before the range | `test_sort_sliced_list` |  | caught |
| V32 | guard skips rows starting at child offset 0 (tests offset, not size) | `test_sort_list` |  | caught |
| V33 | all-empty resolved by max instead of min | `test_sort_list`, `test_sort_sliced_list` |  | caught |
| V34 | child ranked with default options | `test_sort_sliced_list` |  | survives |
| V35 | V6 + V7, no empty-row handling at all | **none, survives** | performance only | not run |

All benign survivors except L15, L16, V23 and V26 rank a range at least as wide as the branch does. L16 and V26 are the old code. L15 and V23 rank only the span of the valid rows, which can be tighter than the branch when null rows have elements.

## Proposed test

VERIFIED: passes on the branch and on the baseline, passes `cargo fmt --check` and `cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings`, and applies with `git apply` to 17495e6b. With it, V7 and L13 are caught and the only mutant lost is V34.

```diff
diff --git a/arrow-ord/src/sort.rs b/arrow-ord/src/sort.rs
index fe61dec48..57457b7e7 100644
--- a/arrow-ord/src/sort.rs
+++ b/arrow-ord/src/sort.rs
@@ -5007,74 +5007,40 @@ mod tests {
         assert_eq!(sort_indices.values(), &[1, 2, 0]);
     }
 
-    fn test_sort_sliced_list_arrays<O: OffsetSizeTrait>() {
+    #[test]
+    fn test_sort_sliced_list() {
         let field = Arc::new(Field::new_list_field(DataType::Int32, true));
-        let values = Arc::new(Int32Array::from(vec![
-            Some(0),
-            Some(0),
-            Some(5),
-            Some(7),
-            Some(7),
-            Some(3),
-            None,
-            Some(3),
-            None,
-            Some(5),
-            Some(0),
-        ]));
-        let nulls = NullBuffer::from(vec![true, true, false, true, true, true, true, true]);
-        let to_offsets = |v: &[usize]| v.iter().map(|&x| O::usize_as(x)).collect::<Vec<_>>();
+        let values = Arc::new(Int32Array::from(vec![0, 0, 5, 3, 0, 3, 5]));
 
-        // Rows 1..7 of each parent are [5], NULL, [], [3, NULL], [3], [NULL]
-        let mut parents: Vec<ArrayRef> = vec![Arc::new(GenericListArray::<O>::new(
+        // Rows 1..5 of each parent are [5], [], [3, 0], [3]
+        let mut parents: Vec<ArrayRef> = vec![Arc::new(ListArray::new(
             field.clone(),
-            OffsetBuffer::new(to_offsets(&[0, 2, 3, 5, 5, 7, 8, 9, 11]).into()),
+            OffsetBuffer::from_lengths([2, 1, 0, 2, 1, 1]),
             values.clone(),
-            Some(nulls.clone()),
+            None,
         ))];
-        // As list views, the rows are out of order and overlap, and the empty row points
-        // before or after the elements of the other rows
-        for empty_offset in [0, values.len()] {
-            parents.push(Arc::new(GenericListViewArray::<O>::new(
+        // As list views, the rows are out of order, and the empty row points before or after
+        // the elements of the other rows
+        for empty_offset in [0, 7] {
+            parents.push(Arc::new(ListViewArray::new(
                 field.clone(),
-                to_offsets(&[0, 9, 3, empty_offset, 5, 5, 6, 9]).into(),
-                to_offsets(&[2, 1, 2, 0, 2, 1, 1, 2]).into(),
+                vec![0, 6, empty_offset, 3, 5, 0].into(),
+                vec![2, 1, 0, 2, 1, 2].into(),
                 values.clone(),
-                Some(nulls.clone()),
+                None,
             )));
         }
 
         for parent in parents {
-            for (descending, nulls_first, expected) in [
-                (false, true, [1, 2, 5, 4, 3, 0]),
-                (false, false, [2, 4, 3, 0, 5, 1]),
-                (true, true, [1, 5, 0, 3, 4, 2]),
-                (true, false, [0, 3, 4, 5, 2, 1]),
-            ] {
-                let options = Some(SortOptions {
-                    descending,
-                    nulls_first,
-                });
-                let sliced = parent.slice(1, 6);
-                for limit in [None, Some(4)] {
-                    let indices = sort_to_indices(&sliced, options, limit).unwrap();
-                    assert_eq!(indices.values(), &expected[..limit.unwrap_or(6)]);
-                }
+            let indices = sort_to_indices(&parent.slice(1, 4), None, None).unwrap();
+            assert_eq!(indices.values(), &[1, 3, 2, 0]);
 
-                // Only a null row and an empty row
-                let indices = sort_to_indices(&parent.slice(2, 2), options, None).unwrap();
-                let expected = if nulls_first { [0, 1] } else { [1, 0] };
-                assert_eq!(indices.values(), &expected);
-            }
+            // Only the empty row
+            let indices = sort_to_indices(&parent.slice(2, 1), None, None).unwrap();
+            assert_eq!(indices.values(), &[0]);
         }
     }
 
-    #[test]
-    fn test_sort_sliced_list() {
-        test_sort_sliced_list_arrays::<i32>();
-        test_sort_sliced_list_arrays::<i64>();
-    }
-
     #[test]
     fn sort_struct_fallback_to_lexsort() {
         let float = Arc::new(Float32Array::from(vec![1.0, -0.1, 3.5, 1.0]));
```

### Alternative: keep the current test and only close the gaps

VERIFIED against V7 and L13 only:

- remove the last child value (`Some(0)`);
- change the list offsets to `[0, 2, 3, 5, 5, 7, 8, 9, 10]` and the last list-view size to 1;
- replace the "Only a null row and an empty row" block with `sort_to_indices(&parent.slice(3, 1), options, None)`, expected `[0]`.

## Not checked

- The full workspace test suite, and the benchmarks beyond reading how their list-view input is built.
- Whether the null-order gap for list views (V34) is already reported upstream.
- The mutants in release mode, except V7 and L13.

The review worktree `/home/user/upstream/arrow-rs-wt/review-mutation` is clean at 17495e6b (`git diff` empty). Its build directory was deleted.
