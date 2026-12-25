# Check of the mutation review's finding T1

Reviewed: branch `sort-sliced-list` at 17495e6b, in my own worktree `review-verify-mutation`.

| Id | Verdict | Severity |
|---|---|---|
| T1 | confirmed | P2 (unchanged) |

## T1: the all-rows-empty case of `sort_list_view` is not tested

The finding is correct. The shipped code handles the case; only the test is missing.

What I ran (all VERIFIED):

- Shipped code: 44 tests pass with `cargo test -p arrow-ord --lib sort`.
- With `let first = first.min(last);` deleted from `sort_list_view`:
  - the same 44 tests pass, and so does the whole crate (278 unit tests, 7 doc tests);
  - the tests of `arrow`, `arrow-row` and `arrow-select` pass too, except `util::test_util::tests::test_happy`. That one needs the `testing` submodule, which my worktree does not have, and it fails the same way on the shipped code.
- I added temporary tests that use the list-view parents of the branch's test, with `i32` and `i64` offsets:

| Input | Line deleted | Shipped code |
|---|---|---|
| `slice(2, 2)`, as in the current test | passes | passes |
| `slice(3, 1)`, only the empty row | panics | `[0]` |
| list view of size-0 rows, one of them null, empty child | panics | `[1, 0, 2]` |
| list view with no rows | passes | passes |

- The first three rows were run in debug and release. The panic is "attempt to subtract with overflow" in debug (sort.rs:606) and "offset overflow" in release (arrow-buffer/src/buffer/scalar.rs:78).
- `new_null_array` of a list view type, 3 rows: also panics with the line deleted (debug only). So an ordinary all-null list view column depends on this line, not only a column of empty lists. The original finding does not mention this.

Why the current block misses the case (VERIFIED by reading): the null row of the list-view parents has size 2. The range loop looks at sizes, not at validity, so that row sets `first` to 3.

One limit on the wording: a list view with no rows does not reach the line, because `sort_to_indices` returns early for an empty array.

### Severity

P2 is right. No result is wrong today. But this change adds the line, a panic follows if it is lost, common input reaches it, and the test block that looks like it covers the case does not.

### Recommended correction

Replace the "Only a null row and an empty row" block with:

```rust
                // Only the empty row
                let indices = sort_to_indices(&parent.slice(3, 1), options, None).unwrap();
                assert_eq!(indices.values(), &[0]);
```

VERIFIED: this passes on the shipped code, passes `cargo fmt --check`, and fails when the line is deleted. I compared the old and new block on six other states of the code: unchanged, `max` instead of `min`, no early return for empty rows, `saturating_sub` instead of that return, no guard and no early return, and all three pieces removed. The result was the same with both blocks, so the replacement loses nothing there.

The line is needed only because the range loop skips empty rows. With the guard, the early return and this line all removed, all 44 tests pass, also with the corrected test. If the authors drop that handling, T1 no longer applies.

## Not checked

- The full rewritten test proposed in `mutation.md`; I tested only the block replacement above.
- The other findings in that report (T2 to T4) and the rest of its mutant table.
- The full workspace test suite.

My worktree is clean and my build directory was deleted.
