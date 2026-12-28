# Validation of the List and LargeList pair

**December 27–28, 2026 UTC.** This is a Codex verification of the
[smaller change](../../../implementation/arrow-rs-sort-sliced/list-only/).
Prior independent reviews covered earlier implementations. No human sign-off
or fork CI has been recorded.

## Exact inputs

Both worktrees start at [Arrow `aa1980e4`](https://github.com/apache/arrow-rs/commit/aa1980e4f29f03b730d1448a38985508e10cfe28).
Applying the two diffs in order in a separate Git index reproduced the benchmark
tree `d0d84fe2cc6b56102b134168145029fc5df8aae1` and candidate tree
`f9389e38e2c591fddca76c8cdff88de957403778`. The [older pin](../../../repositories/pins.md)
also accepted the two diffs. The List-only builds and measurements use the newer pin.

| Scratch commit | File changed | Diff size |
|---|---|---:|
| `b49b9ba57acec48f10f01e29dac0e16a14650293` | `arrow/benches/sort_kernel.rs` | +27, −2 |
| `35ca7bba51dd1f83efe67bc07bc90656b2729cc2` | `arrow-ord/src/sort.rs` | +39, −4 |

The production change edits only `sort_list`. The second diff also adds one test.
The [diff files](../../../implementation/arrow-rs-sort-sliced/list-only/)
have these SHA-256 values.

```text
79cc75dbdba78da005a44c663cfcf02df4d8eabb548f5031d0c8ec947b06db0c  0001-bench.diff
eef6dd662016ed83544a77d5d88781cb4f735eaf21fda6606c8ce6e56b507220  0002-fix.diff
```

## Checks

The [archive](list-only-logs.zip) includes output from the checks and a script
for the deliberate test breakages. Choose `variant=list-only` in the
[worktree instructions](../../../repositories/pins.md#recreate-a-pair-of-trees),
then use the [commands](../../../implementation/arrow-rs-sort-sliced/list-only/#apply-and-check).
The [environment record](../../../benchmarks/environment/environment.md)
lists the machine and build flags. The Rust toolchain was 1.101.0 unless marked.
The Arrow test data was `735ae7128d57` and Parquet test data was `3acde70509f9`.

| Check | Result | Archive file |
|---|---|---|
| `git diff --check HEAD~2 HEAD` and tracked worktree status | clean | `source.log` |
| `cargo fmt --all -- --check` | passed | `fmt.log` |
| `typos --config typos.toml` | passed | `typos.log` |
| `cargo test -p arrow-ord --all-features` | 278 unit and 7 documentation tests passed | `ord-test.log` |
| Clippy on `arrow-ord` and the workspace with all targets, all features and warnings denied | passed | `ord-clippy.log` and `full-clippy.log` |
| `cargo test --workspace --no-fail-fast` | 8,912 passed, 0 failed, 34 ignored | `workspace.log` |
| `cargo bench -p arrow --features test_utils --bench sort_kernel -- --test list` | all four cases passed on both sides | `bench-base.log` and `bench-cand.log` |
| Libraries on Rust 1.88.0 | passed with one pre-existing warning | `msrv.log` |
| Both [WebAssembly build commands](https://github.com/apache/arrow-rs/blob/aa1980e4f29f03b730d1448a38985508e10cfe28/.github/workflows/arrow.yml#L181-L188) | passed | `wasm32-unknown-unknown.log` and `wasm32-wasip1.log` |
| [Differential test](../harness/correctness-fuzzer/compare.sh) | 400,000 arrays per side, 0 mismatches and 0 panics | `diff-list.log` |

The workspace passed 8,166 tests across 52 unit and integration binaries, with 18
ignored. The other 746 passes and 16 ignored cases came from 28 documentation
targets. As in [the version 4 check](verification.md#what-the-workspace-run-included),
the workspace used offline Cargo, the local Python library directory and permission
to bind local test sockets. Counts from the package-only run are separate.
The formatting and spelling checks are silent on success.

The minimum-version check used `cargo +1.88.0 check --locked -p arrow-ord -p arrow --lib`.
Rust 1.88 does not recognize the `mismatched_lifetime_syntaxes` lint allowed on
line 52 of `arrow-ipc/src/lib.rs`. A Git comparison confirmed that this file was
unchanged from the base commit. WebAssembly checks built both targets with
`--locked --offline`. No tests ran in a WebAssembly runtime.

## Can the new test catch a broken implementation?

The focused test sorts an i32 List slice starting at child offset two. It covers a
null list, an empty list and child nulls in all four combinations of sort direction
and null placement. In a separate disposable worktree, the test detected all six deliberate
correctness errors. It also passed on the old kernel and on a variant that
always constructed a slice, confirming that ordering tests alone cannot demonstrate
the reduction in work.

| Variant | Observed test result |
|---|---|
| Proposed change | Passed |
| Old `sort_list` with the new test | Passed |
| Always slice even for full coverage | Passed |
| Omit rebasing the row start or omit rebasing the end | Both detected |
| Use `last` as the length or rank from zero | Both detected |
| Decide full coverage using the last offset alone | Detected |
| Use default child options regardless of requested order | Detected |

`mutations.log` includes the six expected test failures. Each variant had to
compile and run the one targeted test. Compile errors could not count as detection.
The script also checked that it had restored the source. To repeat, extract
`mutations.py` from the ZIP and run it in a disposable worktree of the two candidate
commits with the test data initialized, an offline Cargo cache and a clean Git
status. The script checks the candidate tree ID before making temporary edits.

## Independent ordering model

The existing [oracle](../harness/correctness-fuzzer/) exercises both offset widths
and limits. The same 400,000 generated arrays yielded identical 94,774,444-byte
index files on both sides. Deliberately wrong options produced 7,268 mismatches
among 20,000 control arrays, with no panics. Both output files had SHA-256

```text
23a5acb532aea86bb0fcf019ae950fb0c3f664b024f7a681b7adce5764805eb2
```

These cases include ListView controls and reuse the earlier seeds. The separate
runs do not increase the number of distinct generated arrays. Exact index equality
includes ties in these builds. `sort_to_indices` remains unstable.

## Performance and review limits

See the [paired measurements](../../../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md)
for all four Criterion cases, ten full or tiny List cases, nine unchanged ListView
controls and two build profiles. Unchanged ListView cases kept their allocation totals
and instruction counts. The default profile added 21–22 instructions for each
measured full-size List sort. One codegen unit still showed an extra 2.63%
on the presorted singleton case.

The change leaves all ListView code alone. Version 4's empty-offset issue C1 and
the test gap DT1 concern that other implementation. The earlier Miri and larger
mutation campaigns have not been repeated for this pair. The frequency of these
inputs in production is unknown.
