# Rank the visible child of List and LargeList arrays

This [benchmark](0001-bench.diff) and [fix](0002-fix.diff) are a standalone pair.
Apply them to an unmodified Arrow checkout. **Do not stack them with [version 4](../).**
The two pairs edit the same files. This one keeps `sort_list_view`, dictionary sorting
and the public API unchanged. See the [measurements](../../../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md),
[checks](../../../reviews/arrow-rs-sort-sliced/round2/list-only.md) and
[submission draft](../../../pull-requests/arrow-rs-sort-sliced/list-only-draft.md).

## Why the smaller change

The two offsets at the ends of a List identify the child range in constant time.
A ListView permits overlapping and out-of-order rows. Its empty rows can point anywhere
in the child. Version 4 scans the rows and handles each empty row separately. The
[controlled test](../../../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md#2-isolating-the-empty-row-cost)
found a substantial cost when empty and single-element rows are interspersed.
Keeping that function unchanged avoids introducing the extra work. A sliced ListView
still ranks its entire child with this proposal.

## Read the fix

1. A valid List has `len + 1` nonnegative, nondecreasing offsets. Every row's start
   and end lie in the closed interval from `first` to `last`. The last offset is at
   most the length of `values`. The same invariants apply to LargeList.
2. When the range already covers the child, pass the borrowed child directly to
   `child_rank`. This avoids an allocation for the array slice on full inputs. Otherwise
   use `values.slice(first, last - first)`. The slice shares the underlying buffers.
3. Store a borrowed rank slice and copy that reference, the offset slice and `first`
   into the iterator closure. The vector that owns the ranks stays alive through
   `sort_impl`. Subtract `first` from both offsets of each valid row.
4. Removing elements outside the range can change the numerical ranks. For any two
   retained values it preserves the outcome of comparison, including equality and
   ordering of child nulls. Each lexicographic comparison therefore has the same
   result. The outer sort still handles direction, null lists, ties and limits.

Empty rows produce an empty rank slice, including `0..0` when the child span is
empty. Null rows may hide values that stay inside the span. These still contribute
to ranking cost. A small positive limit continues to rank the span. There is no
promise of stable tie order. The new focused test uses i32 offsets and a nonzero
starting offset. The [separate comparison harness](../../../reviews/arrow-rs-sort-sliced/harness/correctness-fuzzer/)
also covers i64 offsets and limits.

For a worked example, [follow each row through the sort](../../../learning/arrow-rs-sort-sliced-briefing.md#trace-the-six-row-test)
and run the same assertions on the two kernels.

## Apply and check

Use the [worktree instructions](../../../repositories/pins.md#recreate-a-pair-of-trees)
with `variant=list-only`. After creating both trees, in the same shell, run

```bash
(
    cd "$work/cand" || exit
    export ARROW_TEST_DATA="$PWD/testing/data"
    export PARQUET_TEST_DATA="$PWD/parquet-testing/data"
    git diff --check HEAD~2 HEAD
    cargo fmt --all -- --check
    typos --config typos.toml
    cargo clippy --locked --workspace --all-targets --all-features -- -D warnings
    cargo test --locked -p arrow-ord --all-features
    cargo test --locked --workspace --no-fail-fast
)
cd "$oss"
sh reviews/arrow-rs-sort-sliced/harness/correctness-fuzzer/compare.sh \
    "$work/base" "$work/cand" "$work/comparison" 400000
python3 benchmarks/scripts/interleaved.py --base-dir "$work/base" \
    --cand-dir "$work/cand" --bench sort_kernel --filter list \
    --rounds 10 --out "$work/criterion"
```

The `list` filter selects the four added cases at the checked revision. The baseline
and candidate each include the benchmark. For a quick check use `cargo bench -p arrow
--features test_utils --bench sort_kernel -- --test list` in each checkout. The
[measurement report](../../../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md)
also includes the allocation, instruction and control commands.

### Additional compatibility checks

These use the two WebAssembly targets from Arrow's workflow and a separate Rust
1.88.0 toolchain for the library check.

```bash
cd "$work/cand"
rustup target add wasm32-unknown-unknown wasm32-wasip1
cargo build --locked -p arrow --no-default-features --features=json,csv,ipc,ffi,jiff --target wasm32-unknown-unknown
cargo build --locked -p arrow --no-default-features --features=json,csv,ipc,ffi --target wasm32-wasip1
cargo +1.88.0 check --locked -p arrow-ord -p arrow --lib
```

## Suggested commit subjects

- `bench(arrow): measure sorting sliced and compact lists`
- `perf(arrow-ord): restrict child ranking to the offsets of a sliced list`

Only the two diffs belong to the proposed upstream change. Keep the local test
harness, review notes and scratch commits in this workspace. The author must
review the patch and disclose AI involvement before submission.
