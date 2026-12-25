# Issue draft (not posted)

Repository: apache/arrow-rs. Form: "Feature request" (the project files performance work as
enhancements). Rewrite it in your own words and replace the numbers with the ones from your own
run of the reproducer before you post it. Lines in *italics* are notes to you, not part of the issue.

---

**Title:** `sort_to_indices` on a sliced list array ranks the whole child array of its parent

**Is your feature request related to a problem or challenge?**

`sort_list` and `sort_list_view` in `arrow-ord/src/sort.rs` begin with

```rust
let rank = child_rank(array.values().as_ref(), options)?;
```

For a sliced `ListArray`, `LargeListArray`, `ListViewArray` or `LargeListViewArray`, `values()` is
the child array of the array the slice was taken from. So each call ranks, and allocates for,
every child value of the parent, however few rows the slice has. Passing a `limit` does not avoid
it, because the child is ranked first.

Sorting an array in slices therefore costs one sort of the whole child per slice:

```rust
use arrow::array::{Array, Int64Array, ListArray};
use arrow::buffer::OffsetBuffer;
use arrow::compute::sort_to_indices;
use arrow::datatypes::{DataType, Field};
use std::{sync::Arc, time::Instant};

fn main() {
    const ROWS: usize = 262_144;
    const SLICES: usize = 32;
    // 262,144 lists of 4 pseudo-random values each
    let child = (0..ROWS as i64 * 4).map(|i| i.wrapping_mul(0x9E37_79B9_7F4A_7C15_u64 as i64));
    let child = Arc::new(Int64Array::from_iter_values(child));
    let field = Arc::new(Field::new("item", DataType::Int64, true));
    let offsets = OffsetBuffer::from_lengths(vec![4; ROWS]);
    let list = ListArray::new(field, offsets, child, None);

    let t = Instant::now();
    sort_to_indices(&list, None, None).unwrap();
    println!("whole array, 1 call: {:?}", t.elapsed());

    let rows = ROWS / SLICES;
    let t = Instant::now();
    for i in 0..SLICES {
        let slice = list.slice(i * rows, rows);
        // The slice has rows * 4 visible child values, but values() returns all of them
        assert_eq!(slice.values().len(), ROWS * 4);
        sort_to_indices(&slice, None, None).unwrap();
    }
    println!("same rows, {SLICES} slices: {:?}", t.elapsed());
}
```

With arrow 60.2.0, release build:

```
whole array, 1 call: TBD-MRE-WHOLE
same rows, 32 slices: TBD-MRE-SLICES
```

*Replace with your own output. The figures above are from the machine described in
`benchmarks/environment/environment.md` (4 virtual x86-64 cores); five runs are in
`benchmarks/raw-results/arrow-rs-sort-sliced/reproducer-arrow-60.2.0.txt`.*

`FixedSizeListArray` is not affected, because its `slice` slices the child.

**Describe the solution you'd like**

Rank only the part of the child that the rows of the array use, and shift each row's range by the
start of that part. For a list that part is `offsets().first()..offsets().last()`. For a list view it
runs from the smallest offset to the largest end of the rows that are not empty.

This is what #7996 did for the row format and #11359 for casts.

**Describe alternatives you've considered**

A caller can call `minify` (#12184) on each slice before sorting it. That works, but it copies the
visible values, and every caller has to know that sorting a slice needs it.

**Additional context**

- Ranking the child came in with #4613 for lists and #9347 for list views.
- Fixes for the same pattern in other kernels: #7996 (row format), #11270 (`concat`), #11359
  (casts), #11360 (`take`).
- `sort_dictionary` also ranks every dictionary value, used or not. That needs a different
  approach, since keys can point anywhere, and I would keep it out of this change.
- I have a patch with benchmarks and a test, and I would like to open a pull request for it.
  *Say here how AI was involved, truthfully. For example: "I found this with the help of an AI
  coding assistant and have reproduced it myself with the program above." Keep the second half
  only if you have.*

**Willingness to contribute:** I plan to contribute to this feature independently
*(choose the matching option in the form's dropdown)*.

---

## Notes for you (not part of the issue)

- Every pull request and issue number above was checked against GitHub on 2026-12-25
  (`../../reviews/arrow-rs-sort-sliced/`). Open each link once more before posting.
- No existing issue or pull request for this problem was found on 2026-12-25 (two independent
  searches, 48 queries in total, plus a file-level check of every open pull request that has a merge
  ref). Repeat the search on the day you post.
- Do not mention or ping maintainers, and do not ask for assignment.
- If you prefer, the benchmark figures from the pull request draft can replace the reproducer
  output: a 4,096-row slice of a 262,144-row `List<Int64>` sorts in TBD-BASE-SLICED, the same rows
  as their own array in TBD-BASE-COMPACT.
