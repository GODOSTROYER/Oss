# Draft issue and PR for List and LargeList

Use this draft with the [List-only pair](../../implementation/arrow-rs-sort-sliced/list-only/).
Review the [evidence](CONTRIBUTION-REPORT.md), rerun the [60.3.0 reproducer](reproducer/),
replace the measurements and rewrite the text. No public issue or PR has been filed.
The wider and narrower scopes are alternatives.

## Issue

**`sort_to_indices` ranks the entire child when sorting a slice of a List or LargeList**

**Is your feature request related to a problem or challenge?**

Sorting small batches sliced from a large List can repeatedly rank child values
outside the batch. With 262,144 rows of four Int64 values, each of 32 slices has
32,768 values in its offset range. Each call to `sort_to_indices` still sees
1,048,576 child values and passes them all to `child_rank`. A small positive
limit also pays this cost.

This reproduces the behavior with `arrow` and `arrow-ord` 60.3.0.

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

One release run on a shared x86-64 VM gave

```text
whole array, 1 call: 125.813746ms
same rows, 32 slices: 1.285568662s
```

The two workloads return different groups of indices. This illustrates repeated
work on the same child. Paired benchmarks compare the same sort between builds.

**Describe the solution you'd like**

In `sort_list`, rank the child between the first and last offsets, then subtract
the first offset from both bounds of each row. Borrow the child directly when the
offsets already cover it. This works for both List and LargeList, including empty rows.

**Describe alternatives you've considered**

Callers can compact each slice with `minify`. That adds a copy. ListView needs
different bounds logic because rows can overlap and appear in any order. An
initial experiment slowed unsliced views containing irregularly placed empty rows.
This proposal leaves that kernel alone.

**Additional context**

Related work includes #7996, #11359 and #11360. A local patch and benchmarks exist.
AI coding tools helped find and reproduce the problem and prepare the change, tests,
benchmarks and draft text.

## Pull request

**Proposed title**  `perf(arrow-ord): restrict child ranking to the offsets of a sliced list`

### Which issue does this PR close?

Add the reference after filing. Use a closing reference only if the entire issue is covered.

### Rationale for this change

Sorting batches sliced from a large List ranks the entire child for every batch.
For 4,096 four-element lists sliced from a parent of 262,144 rows, the change
reduces the number of ranked child values from 1,048,576 to 16,384.

### What changes are included in this PR?

The first commit adds four `sort_kernel` benchmarks. The second updates `sort_list`
for List and LargeList. Nondecreasing offsets bound every row within `first..last`.
Ranking that range preserves order and equality among all retained values. The code
rebases both ends of each row. Full-span arrays reuse the original child. Values
hidden under null lists can still contribute to ranking work inside the span.

Run `cargo bench -p arrow --bench sort_kernel --features test_utils -- list`.
Each slice starts at row 131,072. Compact twins use `minify` before timing.

| Criterion case | Baseline µs | Proposed µs | Change (range) | Slower pairs |
|---|---:|---:|---:|---:|
| `sort sliced list<i64>[0-8] nulls to indices 2^12` | 32,000.10 | 479.57 | -98.4% (-98.6% to -98.3%) | 0/10 |
| `sort list<i64>[0-8] nulls to indices 2^12` | 475.27 | 486.50 | +2.2% (-7.2% to +11.8%) | 7/10 |
| `sort sliced list<i64>[4] to indices 2^12` | 38,495.83 | 565.77 | -98.5% (-98.8% to -98.3%) | 0/10 |
| `sort list<i64>[4] to indices 2^12` | 544.01 | 552.83 | 0.0% (-5.1% to +12.6%) | 5/10 |

Times are the medians of ten process medians per side on a shared x86-64 VM,
Rust 1.101.0, Arrow `aa1980e4`. The starting side alternates. Changes use the
median of ten paired ratios minus one. Ranges give the smallest and largest
paired changes. All 20 sliced pairs improved. The two compact cases
had paired median changes of +2.2% and 0.0%. Both had faster and slower rounds.
A separate check of a one-row List was slower in eight of ten pairs (median
+3.3%). On a variable-length Int64 List slice without nulls, requested bytes
fell from 21,139,088 to 461,860, with seven allocation calls instead of six.

### Are these changes tested?

`test_sort_sliced_list` checks the output indices for a slice with a nonzero
starting offset, an empty list, a null list and null elements under all four
combinations of direction and null placement. It checks ordering. The benchmarks
measure the decrease in work.

The local workspace run passed 8,912 tests with 34 ignored. The package test,
formatting, Clippy and WebAssembly builds passed. A separate differential check
returned identical indices on 400,000 generated arrays, including LargeList,
limit cases and unchanged ListView controls. The Rust 1.88 library check passed
with an unknown lint warning in unchanged `arrow-ipc` code.

### Are there any significant user-facing changes?

No public API or ordering guarantee changes. Equal rows can still be reordered.
The ListView, FixedSizeList and dictionary functions are unchanged.

### AI usage disclosure

Claude Code helped find the problem and drafted the initial patch and benchmarks.
Codex narrowed the scope, revised the implementation and test, ran validation
and benchmarks, and drafted the issue and PR text.

---

**Owner notes.** Describe your personal review and testing accurately in the
disclosure. Refresh the [duplicate check](../../reviews/arrow-rs-sort-sliced/round2/documents.md#upstream-check).
Use the [feature request form](https://github.com/apache/arrow-rs/issues/new?template=feature_request.yml)
and [PR template](https://github.com/apache/arrow-rs/blob/aa1980e4f29f03b730d1448a38985508e10cfe28/.github/pull_request_template.md).
Read the [submission steps](README.md) before any public action.
