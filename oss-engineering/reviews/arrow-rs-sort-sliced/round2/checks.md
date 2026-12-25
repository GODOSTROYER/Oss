# Round 2, checks: would CI pass, and is the change still needed

Reviewed 2026-12-25, 06:03 to 06:55 UTC. Version 4: `e4a107be` (fix and test) on `7271767d`
(benchmarks) on pinned main `11f2fdb6`. Both diff files are byte-identical to those commits.

**Verdict: all checks passed, no findings.** Upstream main still has the problem, nobody else is
fixing it, and both diffs apply cleanly to today's main.

## How it was run

- Own worktrees: `r2-checks` (version 4), `r2-checks-base` (benchmark commit plus only the test
  hunks), `r2-checks-main` (today's main plus both diffs).
- Rust 1.100.1 from `rust-toolchain.toml`, `CARGO_INCREMENTAL=0`, `RUSTFLAGS="-C debuginfo=1"` (CI's
  value), `CARGO_BUILD_JOBS=3`. The host is not CI's `amd64/rust:1` container.
- Tool versions: typos 1.37.0 (the version CI pins), cargo-shear 1.14.1, hawkeye 7.3.0. The tools and
  the test data submodules are the copies round 1 fetched.
- The machine restarted during a first attempt. Its build output was deleted and every check was run
  again from the start. Only the second run is reported.
- Other reviewers were building at the same time, so times are only indicative.

## Version 4 (`e4a107be`)

Every row ended with exit code 0.

| CI job | Command | Result | Time |
|---|---|---|---|
| rust / Lint | `cargo fmt --all -- --check` | pass | 8 s |
| rust / Unused dependencies | `cargo shear --deny-warnings` (workspace, then the two pyarrow crates) | pass, 3 runs | 16 s |
| dev / Typos | `.github/ci/scripts/typos_check.sh` | pass; `typos --files` confirms both changed files are scanned | 2 s |
| dev / License headers | `hawkeye check --fail-on-unknown` | pass, 898 files | 1 s |
| arrow / Clippy | `cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings` | pass | 41 s |
| arrow / Clippy | `cargo clippy -p arrow --all-targets --all-features -- -D warnings` | pass | 129 s |
| arrow / Test | `cargo test -p arrow-ord --all-features` | pass, 278 unit + 7 doc | 77 s |
| arrow / Test | `cargo test -p arrow` | pass | 136 s |
| arrow / Test | `cargo test -p arrow --features=force_validate,prettyprint,ipc_compression,ffi,chrono-tz` | pass | 76 s |
| arrow / Test | same plus `jiff` | pass | 72 s |
| arrow / Test | `cargo test -p arrow-row --all-features` | pass | 56 s |
| arrow / Test Release Mode | `cargo test --lib --tests --release -p arrow-ord` with `-C target-cpu=native` | pass, 278 | 230 s |
| arrow / Check Compilation | the eight `cargo check -p arrow ...` commands | pass, 8 runs | 61 s |
| arrow / Build wasm32 | `cargo build -p arrow --no-default-features --features=json,csv,ipc,ffi,jiff --target wasm32-unknown-unknown` | pass | 95 s |
| arrow / Build wasm32 | `cargo build -p arrow --no-default-features --features=json,csv,ipc,ffi --target wasm32-wasip1` | pass | 100 s |
| rust / MSRV | `cargo msrv verify --manifest-path ./arrow-ord/Cargo.toml --output-format=json` | compatible with 1.88.0 | 44 s |
| rust / MSRV | same for `./arrow/Cargo.toml` | pass | 22 s |
| docs | `cargo +nightly doc --document-private-items --no-deps -p arrow-ord -p arrow --all-features` with CI's `RUSTDOCFLAGS` (`-Dwarnings ...`) | pass | 104 s |
| API changes | `cargo semver-checks check-release --baseline-rev 11f2fdb6... --release-type minor -p arrow-ord -p arrow --all-features` | no semver update required, both crates | 191 s |

Not run by CI in this form:

| Command | Result | Time |
|---|---|---|
| `cargo bench -p arrow --bench sort_kernel --features test_utils --no-run` | pass | 437 s |
| `cargo bench -p arrow --features test_utils --bench sort_kernel -- --test "list"` | pass, all 8 new benchmarks ran once each | 1 s |
| `cargo +1.88.0 check -p arrow-ord --all-features` | pass | 32 s |
| `cargo build -p arrow-ord --target wasm32-unknown-unknown` | pass | 25 s |
| `cargo check -p arrow-ord --tests` for `x86_64-pc-windows-msvc` and `aarch64-apple-darwin` (type check only) | pass | 20, 19 s |

## Miri

Nightly 1.103.0 (2026-12-24), CI's flags `-Zmiri-disable-isolation -Zmiri-no-extra-rounding-error`.

| Command | Result |
|---|---|
| `cargo miri test -p arrow-ord --lib sort::tests::test_sort_sliced_list` | pass, the test takes 1.75 s |
| `cargo miri nextest run --test-threads 2 -p arrow-ord --features arrow-array/ffi --no-fail-fast -E "test(/^sort::tests/)"` | 39 run, 39 counted as passed, 402 s; the new test took 11 s here, under load |
| `cargo miri test -p arrow-ord --lib sort::tests::test_sort_list_of_booleans` | pass, 53 s |

The last row is there because that existing test hit the 120 s limit in the nextest run, and the
repository's profile counts a timeout as a pass. Run alone, it finishes and passes. The other tests
in `sort::tests` that Miri does not run are marked as ignored under Miri on main already.

## New test on the unfixed code

`r2-checks-base` differs from version 4 only in the non-test hunks of `sort_list` and `sort_list_view`.

`cargo test -p arrow-ord --all-features --lib sort::tests`: 44 passed, 0 failed, among them
`test_sort_sliced_list`. So the test does not depend on the fix. It checks results, which the fix
does not change; it does not guard the speed.

## Freshness

- Upstream main is `1ab61900` (fetched 06:07 UTC, unchanged at 06:53 UTC), the same commit as in round 1.
- Commits since `11f2fdb6`: `e967b007` (#12628, run arrays) and `1ab61900` (#12904, extension types).
  Neither touches `sort.rs`, `rank.rs`, `sort_kernel.rs` or any other file in `arrow-ord` or `arrow/benches`.
- Main still ranks the whole child: `child_rank(array.values().as_ref(), options)` at lines 571 and
  591 of `arrow-ord/src/sort.rs`. The same call at line 613 is for fixed-size lists, whose `slice`
  already slices the child.
- With both diffs on top of `1ab61900`, the two files are identical to version 4:

| Command | Result | Time |
|---|---|---|
| `cargo fmt --all -- --check` | pass | 7 s |
| `cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings` | pass | 37 s |
| `cargo test -p arrow-ord --all-features` | pass, 278 unit + 7 doc | 75 s |
| `cargo clippy -p arrow --bench sort_kernel --all-features -- -D warnings` | pass | 91 s |
| `cargo bench -p arrow --bench sort_kernel --features test_utils --no-run` | pass | 477 s |

## Competing work

No open or recently merged pull request or issue does the same thing.

By file, from git (06:07 to 06:09 UTC, `git ls-remote` and `git fetch` of pull request refs):

- All 243 pull request merge refs: only #12823 changes `sort.rs`; none changes `rank.rs` or `sort_kernel.rs`.
- All 759 pull request heads numbered 11800 and up: #12823 is the only open one that touches the three
  files. The others are #11928 and #12082 (merged, already in the pinned main) and #12435 and #12436 (rstest).
- No pull request newer than #12907 existed at 06:53 UTC.

| Item | State today | Effect on this change |
|---|---|---|
| #12823, packed `lexsort_to_indices` keys | Open, ready for review, no reviews, one comment (2026-12-24), head `84fddea8`, same as in round 1 | None. `git merge-tree` with version 4 is clean; it edits only `lexsort_to_indices` |
| #12434, rstest refactor (issue) | Open, assigned, no activity since 2026-11-24 | None now. Its `sort.rs` pull request, #12435, is closed ("Closed temporarily", 2026-11-24) |
| #12889, `minify`: drop hidden rows | Open, no reviews; new commits were pushed while this review ran | None expected, see below |
| #12890, `minify`: deduplicate dictionaries, merge runs | Open draft, no reviews | None expected |
| #12896, `minify`: fast paths | Open draft, no reviews | None expected |

The benchmarks build their "unsliced" inputs with `minify`, so I read those three diffs (as of
06:07 UTC). #12889 changes what is kept inside nested children, #12890 changes dictionaries and
run-end encoded arrays, and #12896 changes speed only. The benchmark inputs are lists of `i64`, for
which `minify` already drops the data of null rows. From reading, their contents should not change. I did
not run it.

GitHub searches, 06:07 to 06:10 UTC, and one more at 06:53. Pages were read through a fetch tool that returns a summary, so
counts are as summarised.

| Query (arrow-rs unless noted) | Results | Relevant |
|---|---:|---|
| `sort_list` | 1 | no (#3986) |
| `sort_list_view` | 0 | |
| `child_rank` | 1 | #4613, which introduced it in 2023 |
| `sliced sort list` | 13 | no; #7993 is the same kind of problem in RowConverter, fixed in 2025 |
| `sort_to_indices list` | 3 | no |
| `slice sort performance is:open` | 5 | no |
| `is:pr sort created:>2026-12-15` | 6 | only #12823 |
| `sort list updated:>=2026-12-15` | 14 | no |
| `arrow-ord updated:>=2026-12-01` | 4 | only #12823 |
| `is:pr is:merged sort merged:>=2026-11-15` | 20 | no |
| `sort created:>2026-12-22` (06:53) | 4 | no |
| newest 25 issues, newest 25 pull requests | 50 | none on topic |
| datafusion: `sort sliced list updated:>=2026-12-01` | 14 | no |
| Web search limited to github.com | 10 | no |

## Findings

None.

## Not run

- macOS and Windows tests (merge queue only): no such machines. Only the type checks above.
- Integration suite (other Arrow implementations, PyArrow) and the parquet and arrow-flight suites: not
  affected by code in this change beyond compiling, and they need CI's containers in part. Round 1 ran the arrow-flight
  tests and a workspace-wide clippy on the earlier version; I did not repeat them.
- arrow suite tests for crates other than arrow, arrow-ord and arrow-row, and release mode for crates other
  than arrow-ord. Round 1 ran arrow-cast, arrow-json, arrow-cmp, arrow-select and
  arrow-integration-testing on the earlier version. The new changes are private to two functions, one
  test and one benchmark file.
- Docs for the whole workspace: only arrow-ord and arrow.
- Markdown format, audit, zizmor, CodeQL and the CI-configuration self-tests: the change has no Markdown,
  dependency or workflow edits. Round 1 ran the first two.
- Miri outside `sort::tests`.
- Building or testing version 4 merged with #12823: only the text merge was checked.
- Benchmark timings: not part of this review.

Logs: `/tmp/claude-0/s/710034618274/scratchpad/r2-checks/logs/`, with exit codes and times in
`results.tsv` beside it. The three worktrees were left in place; their build output was deleted to free disk space.
