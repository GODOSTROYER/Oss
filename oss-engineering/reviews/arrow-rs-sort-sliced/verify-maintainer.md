# Check of the maintainer review: finding M1

Reviewed: `sort-sliced-list` at 17495e6b9. Only M1 was assigned. M2 and M3 in `maintainer.md` were not checked.

## M1: the all-rows-empty branch of sort_list_view is not tested

Verdict: **confirmed**. Severity: **P2** (unchanged).

This is a test gap, not a bug. The code on the branch handles the case correctly.

### What I ran

All runs were in a separate worktree. "Mutated" means `let first = first.min(last);` (sort.rs line 606) was deleted.

| Source | Command | Result |
|---|---|---|
| Branch as is | `cargo test -p arrow-ord --lib sort` | 44 passed |
| Mutated | `cargo test -p arrow-ord` | 278 unit and 7 doc tests passed; the mutation is not caught |
| Mutated | `cargo test -p arrow-row` | 127 unit and 8 doc tests passed; not caught |
| Mutated, plus the recommended assertion | `cargo test -p arrow-ord` | `test_sort_sliced_list` fails: "attempt to subtract with overflow", sort.rs:606 |
| Mutated, plus the recommended assertion | `cargo test --release -p arrow-ord --lib test_sort_sliced_list` | fails: panic "offset overflow", arrow-buffer scalar.rs:78 |
| Branch, plus the recommended assertion | `cargo test -p arrow-ord` | 278 unit and 7 doc tests passed |

The assertion was added after the "Only a null row and an empty row" check:

    // Only an empty row
    let indices = sort_to_indices(&parent.slice(3, 1), options, None).unwrap();
    assert_eq!(indices.values(), &[0]);

### What I read (VERIFIED)

- The loop does not look at validity. `parent.slice(2, 2)` has sizes [2, 0], so its null row sets the range to 3..5
  and the sentinel is never left in place. The other reviewer is right about this.
- `sort_to_indices` returns early only for an array with no rows or for `limit == Some(0)`. Any other list view whose
  sizes are all zero reaches the line. That includes an array of only null rows with size 0, not just empty rows.
- No file under `arrow/tests` calls a sort kernel.

### Notes

- Severity: the inputs are ordinary (all rows empty, or all null with size 0), and losing the line would cause a panic
  with no failing test. The fix is three lines. P2 fits; someone who weighs only today's behaviour could argue for P3.
- INFERRED: either `empty_offset` value alone reaches the branch, because the offset of an empty row is ignored. Both
  are not needed for coverage, but the loop runs both anyway.

### Not checked

- The full workspace test suite was not run with the mutation, only arrow-ord and arrow-row. A search for sort calls in
  the other crates found no list view sort (benchmarks were not run).
