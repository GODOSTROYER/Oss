# December 27 verification of the sliced-list change

**Version 4 passed on both checked Arrow revisions.** On `aa1980e4` the default
workspace suite passed 8,912 tests with 34 ignored. The same 400,000 generated arrays
produced the same index bytes in the benchmark-only and patched builds.

[Logs from the successful runs](verification-logs.zip) include the full test output,
Clippy, benchmark builds and the comparison summaries. The formatting and spelling
commands emitted no output on success. See the [environment](../../../benchmarks/environment/environment.md)
and [exact trees](../../../repositories/pins.md) for toolchain and revision details.

## Source check

| Check | Original revision | Newer main snapshot |
|---|---|---|
| Upstream commit | `11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a` | `aa1980e4f29f03b730d1448a38985508e10cfe28` |
| Rust version | 1.100.1 | 1.101.0 |
| Local baseline | `cf667537` | `e9b9a5e9` |
| Local candidate | `6c575a7f` | `eabdb1a0` |
| Both plain diffs applied | yes | yes |
| `cargo fmt --all -- --check` | passed | passed |
| `cargo test --locked -p arrow-ord --all-features` | 278 unit and 7 doc passed | 278 unit and 7 doc passed |
| `cargo clippy --locked -p arrow-ord --all-targets --all-features -- -D warnings` | passed | passed, included `-p arrow` too |
| Workspace Clippy with all targets and features | see [earlier checks](checks.md) | passed |
| `typos --config typos.toml` | see earlier checks | passed with typos-cli 1.53.0 |
| `cargo test --locked --workspace --no-fail-fast` | see earlier scoped checks | 8,912 passed, 0 failed, 34 ignored |
| Benchmark binaries | [original runs](../../../benchmarks/candidate/arrow-rs-sort-sliced.md) | both built, all eight `--test list` cases passed on each |

The two proposed diffs change only `arrow/benches/sort_kernel.rs` and
`arrow-ord/src/sort.rs`. On **each** pair of commits, `git diff --abbrev=9 HEAD~1 HEAD`
reproduced the corresponding file byte for byte. Both two-commit diffs passed
`git diff --check HEAD~2 HEAD`. The SHA-256 values are

```text
8c120c36686179fdbb15c49cf8912b1e255a9bed9bbc9a314382c395bb148418  0001-bench.diff
182dec43b7199c82004f642283c908bf28f7632029107eccbd9a3dc9dfddbdc7  0002-fix.diff
```

## What the workspace run included

Using `current-workspace-network.log` in the ZIP, count each final test summary once.

| Harnesses on newer main plus version 4 | Passed | Failed | Ignored |
|---|---:|---:|---:|
| 52 unit and integration test binaries | 8,166 | 0 | 18 |
| 28 documentation test targets | 746 | 0 | 16 |
| Total | 8,912 | 0 | 34 |

The all-feature `arrow-ord` run above is separate. Do not add its counts to the total.
The ignored tests retain upstream's normal settings. One is an unrelated MapArray
slice metadata check. The targeted `test_sort_sliced_list` ran and passed.
The default workspace excludes the two standalone Python test projects.

The first attempt could not link Python. The interpreter reported `/install/lib`,
while its shared library was under `sys.prefix/lib`. Setting `LIBRARY_PATH` and
`LD_LIBRARY_PATH` to that directory fixed the build. The next run encountered
`PermissionDenied` on loopback binds in the Arrow Flight unit and client tests and
the integration testing crate. The complete suite was then rerun with permission
for those sockets and Cargo offline. All 38 previously blocked tests passed.
No tests were edited, filtered out or marked ignored to get the successful run.

## Differential check

[compare.sh](../harness/correctness-fuzzer/compare.sh) builds the existing independent
ordering model against both checkouts. The release profile uses optimization level 2,
debug assertions and overflow checks. Each generated input exercises four sort options,
with and without a limit. The oracle checks values for `sort_to_indices`,
`lexsort_to_indices`, `sort_limit` and `sort`. The dump records the complete index
sequences from `sort_to_indices`, including generated run-end encoded cases.
Byte equality also checks how ties happened to be ordered on these builds.

| Pair | Arrays per side | Oracle mismatches | Panics | Index bytes per side |
|---|---:|---:|---:|---:|
| Newer main baseline vs version 4 | 400,000 | 0 | 0 | 94,774,444 |
| Pinned version 4 vs the separate `select_unpredictable` experiment | 400,000 | 0 | 0 | 94,774,444 |

All four dumps compared equal. SHA-256 was
`23a5acb532aea86bb0fcf019ae950fb0c3f664b024f7a681b7adce5764805eb2`.
Deliberately using the wrong sort options in 20,000 cases gave **7,268 mismatches**
and zero panics in both negative controls. The [original comparison](difftest.md)
used this same first seed range. These are repeated checks on the same inputs,
including empty arrays. They do not increase the number of unique random cases.

Both exploratory changes also passed the 278 unit tests, seven documentation tests
and package-level Clippy on the pin. Their [mixed-row checks](../../../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md)
compare entire index buffers before each measurement. The plain conditional experiment
received no separate 400,000-case run.

## Repeat locally

First [create the two worktrees](../../../repositories/pins.md) using the desired
revision (`variant=v4` or `variant=v4-original`). These commands continue in that shell with `oss` and `work` set.
Initialize the submodules before testing. The newer Arrow test data used
`735ae7128d571398dd798d7ff004adebeb342883` for `testing` and
`3acde70509f990c4ddfe34bf3ab05890657e766c` for `parquet-testing`.

```bash
cd "$work/cand"
cargo fmt --all -- --check
cargo test --locked -p arrow-ord --all-features
cargo clippy --locked --workspace --all-targets --all-features -- -D warnings
typos --config typos.toml
cargo test --locked --workspace --no-fail-fast
for tree in "$work/base" "$work/cand"; do
    (cd "$tree" && cargo bench --locked -p arrow --features test_utils --bench sort_kernel -- --test list)
done
cd "$oss"
sh reviews/arrow-rs-sort-sliced/harness/correctness-fuzzer/compare.sh \
  "$work/base" "$work/cand" "$work/compare" 400000
```

Dependencies were fetched ahead of the runs here. With a warm cache, set
`CARGO_NET_OFFLINE=true`. See the [follow-up](../../../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md)
for measurement commands.

## Limits

This is local Linux x86-64 evidence. No hosted Actions job, Windows or macOS execution,
Arm benchmark or human review was performed in this pass. The [earlier report](checks.md)
records separate Miri, compatibility and cross-compilation checks. Invalid arrays built
through unchecked APIs can violate the invariants used in the range pass
([finding C1](../SUMMARY.md)). The public upstream proposal remains a draft.
