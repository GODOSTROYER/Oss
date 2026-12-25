# Benchmark commit: notes

- Worktree `/home/user/upstream/arrow-rs-wt/bench`, branch `sort-sliced-list-bench`
- Commit `0cd6cf5ea8030b74051e5a9a85c9ee5594667cba`, parent `11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a`
- Subject: `bench(arrow): add sliced list benchmarks to sort_kernel` (style of #12897, `bench(arrow): ...`)
- Only file: `arrow/benches/sort_kernel.rs` (+38, -2). Plain diff: `0001-bench.diff`

**Needs the lead's attention: the local commit message has attribution trailers.** The task asked for
none, but this session's attribution setting adds `Co-Authored-By` and `Claude-Session` lines, and only the
user's own instructions override it. None were found for this repo. `0001-bench.diff` has no commit
message, so the human contributor can apply it and commit under their own identity and wording.
arrow-rs asks for AI use to be disclosed (CONTRIBUTING.md, "AI Generated Submissions"; the PR template
has an "AI usage disclosure" section).

## Benchmarks

Each case builds a parent of 2^18 rows, slices 2^12 rows starting at row 2^17, and sorts the slice.
The control is `minify(&sliced)`: the same rows with a compact child.

| id | input |
|---|---|
| `sort sliced list<i64>[4] to indices 2^12` | well predicted: constant length 4, no nulls |
| `sort list<i64>[4] to indices 2^12` | control |
| `sort sliced list<i64>[0-8] nulls to indices 2^12` | random length 0 to 8, 10% null rows, 10% null child values |
| `sort list<i64>[0-8] nulls to indices 2^12` | control |
| `sort sliced list_view<i64>[0-8] nulls to indices 2^12` | same as above, ListView |
| `sort list_view<i64>[0-8] nulls to indices 2^12` | control; also guards the extra ListView pass in Option A |

Child values are random in every case, including `[4]`; only lengths and validity are predictable there.

Not covered: constant-length ListView, LargeList / LargeListView, `limit`, sparse ListViews.
Dictionary is left out on purpose.

Run:

    CARGO_BUILD_JOBS=2 cargo bench -p arrow --bench sort_kernel --features test_utils -- 'list'

The filter `list` matches exactly these six ids (VERIFIED with `--list`).

## Child elements ranked (MEASURED, deterministic)

From a temporary print in the bench, run with `-- --test 'list'` and then removed. In all three pairs the
control equals the slice, and `sort_to_indices` returns identical indices for both.

| pair | rows | null rows | child of sliced input | child of control | ratio |
|---|---:|---:|---:|---:|---:|
| `list<i64>[4]` | 4,096 | 0 | 1,048,576 | 16,384 | 64.0x |
| `list<i64>[0-8] nulls` | 4,096 | 405 | 944,408 | 14,517 | 65.1x |
| `list_view<i64>[0-8] nulls` | 4,096 | 405 | 944,408 | 14,517 | 65.1x |

## Timings on the benchmark commit (MEASURED, INDICATIVE ONLY)

One run, shared 4-vCPU machine, load average about 8. Criterion estimate with its interval.

| case | sliced | control |
|---|---|---|
| `list<i64>[4]` | 48.9 ms [47.4, 50.6] | 480 us [458, 502] |
| `list<i64>[0-8] nulls` | 46.2 ms [44.5, 47.9] | 436 us [421, 452] |
| `list_view<i64>[0-8] nulls` | 47.9 ms [46.5, 49.2] | 490 us [469, 511] |

The captured log lost the output line for `sort list<i64>[0-8] nulls`; its figures come from criterion's
saved `estimates.json` of the same run. Controls had intervals of about +/-4%, so re-run on a quiet machine
before claiming "no regression".

## Checks

- `cargo fmt --all -- --check`: pass
- `cargo clippy -p arrow --benches --features test_utils -- -D warnings`: pass (toolchain 1.100.1, pinned by the repo)
- `typos`: NOT RUN, not installed
- `cargo test -p arrow-ord --lib sort`: 43 passed (no library code changed)

## For the implementers

### Benchmark conventions (VERIFIED)

- `sort_kernel.rs` is a flat list of `c.bench_function` calls using `bench_sort_to_indices(&arr, None)`. No groups or loops.
- Ids read `sort <type>[<length or range>] [nulls] to indices 2^12`.
- Input helpers are in `arrow/src/util/bench_util.rs` and are seeded: `create_primitive_list_array`,
  `create_primitive_list_view_array`, `create_primitive_fixed_size_list_array`. There is no constant-length List
  helper; `ListArray::from(FixedSizeListArray)` does it. The file had no list benches before.
- `minify_kernels.rs` already uses the "slice from the middle of a parent" form.
- `lexsort.rs` has list columns, unsliced. A single sortable column goes straight to `sort_to_indices`.
- Pass the benchmark commit's SHA as `baseline.ref` for the upstream benchmark runner. The SHA will change when the human recommits.

### List sort tests in `arrow-ord/src/sort.rs` (VERIFIED by reading)

- `test_sort_list_arrays::<T>(data, options, limit, expected_data, fixed_length)`: takes `Vec<Option<Vec<Option<_>>>>`
  and checks sorted values with `sort` / `sort_limit` for List, ListView, LargeList and LargeListView, plus
  FixedSizeList if `fixed_length` is `Some`. Called from `test_sort_list`, which is `#[cfg_attr(miri, ignore)]`.
- `test_sort_boolean_list_arrays` and `test_every_config_sort_boolean_list_arrays`: FixedSizeList, List and LargeList
  only, no ListView. Called from `test_sort_list_of_booleans`.
- `sort_list_equal`: small direct check of `sort_to_indices` indices for FixedSizeList and List.
- `test_lex_sort_mixed_types_with_list`: List and LargeList inside `lexsort`.
- Naming: helpers and most tests are `test_sort_*`; some newer tests have no `test_` prefix.

**Sliced list input is not covered in this file today.** `slice_arrays` slices the expected output only. Sliced input
exists for run arrays (`test_sort_run_inner2`, `test_empty_run`) and `fuzz_partition_validity`. Every list input there
is built from offset 0 with no hidden payload under nulls. Smallest natural extension: a test that slices a parent and
compares with the same rows built unsliced, over the four list types and the option/limit combinations.

### Running arrow-ord tests

    CARGO_BUILD_JOBS=2 cargo test -p arrow-ord --lib sort      # sort tests, run here
    cargo test -p arrow-ord --all-features                     # what CI runs
    cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings   # what CI runs

CI also runs Miri on arrow-ord. Only the first command was run for these notes.

### Surprising or easy to miss

- `minify` compacts a list's child, so do not use it to build test input for hidden payloads under nulls. Build those with `ListArray::new`.
- `sort_impl` is unstable. Compare sorted values, not indices, when rows can tie.
- `[0-8]` inputs contain many empty lists, so the span code must handle rows with `start == end`.
