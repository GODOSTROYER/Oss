# Version 4 issue draft for List and ListView

This is the broader option. See the [List-only draft](list-only-draft.md) and
[review recommendation](CONTRIBUTION-REPORT.md) before choosing a scope.

Use the [feature request form](https://github.com/apache/arrow-rs/issues/new?template=feature_request.yml).
Rerun [the program](reproducer/) with `cargo run --release --locked`. Replace the sample
output with your own, rewrite the text and keep the AI disclosure accurate.

---

**`sort_to_indices` ranks the entire child array when sorting a slice of a List or ListView**

**Is your feature request related to a problem or challenge?**

`sort_list` and `sort_list_view` in `arrow-ord/src/sort.rs` both call

```rust
let rank = child_rank(array.values().as_ref(), options)?;
```

For a sliced `ListArray`, `LargeListArray`, `ListViewArray` or `LargeListViewArray`, `values()` is
the child array of the array the slice was taken from. So each call ranks, and allocates for,
every child value of the parent, however few rows the slice has. The same happens with a positive
`limit`. A zero limit returns early.

For example, this program sorts one parent and then its 32 slices independently.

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

One release run with `arrow` and `arrow-ord` 60.2.0 on a virtual x86-64 machine gave

```
whole array, 1 call: 65.141805ms
same rows, 32 slices: 1.464395313s
```

Across five runs the whole sort took 65–85 ms and the 32 calls took 1.41–1.74 s.
The slices contain 32,768 child values each, but each call sees all 1,048,576 through
`values()`. The two workloads produce different groups of sorted indices.

`FixedSizeListArray` is not affected, because its `slice` slices the child.

**Describe the solution you'd like**

Rank only the part of the child that the rows of the array use, and shift each row's range by the
start of that part. For a list that part is `offsets().first()..offsets().last()`. For a list view it
runs from the smallest offset to the largest end of the rows that are not empty.

This keeps gaps in the span and includes nonempty null rows. Scattered list views may still
span the full child. On compact views with 2,048 empty rows shuffled among 2,048 singletons,
the extra work made sorting 24.7% slower across ten paired runs at `aa1980e4`.
Would a first change limited to List and LargeList be preferable?

**Describe alternatives you've considered**

A caller can call `minify` (#12184) on each slice before sorting it. That works, but it copies the
visible values, and every caller has to know that sorting a slice needs it.

**Additional context**

Related work includes #7996 (row format), #11359 (casts) and #11360 (`take`).
A local patch and benchmark cases exist. AI coding tools helped find and reproduce the
issue and prepared the draft patch, tests, benchmarks and initial write-up.

---

## Owner notes

- Select the form's willingness option that matches your intent. The independent option
  signals ownership to other contributors.
- The sample output is the first complete pair in [the five recorded runs](../../benchmarks/raw-results/arrow-rs-sort-sliced/reproducer-arrow-60.2.0.txt).
  The resolution of the underlying sort crate matters. Use the checked-in lockfile.
- Repeat the [duplicate check](README.md) when filing. No upstream action has been taken.
