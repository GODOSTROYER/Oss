# CI review: `sort-sliced-list` (arrow-rs)

Lens: would continuous integration pass. Reviewed 2026-12-25.
Branch tip `17495e6b` (fix + test) on `0cd6cf5e` (benchmarks) on pinned main `11f2fdb6`.

## Verdict

No findings. Every CI command I ran that touches the changed code passed. Some jobs could not be
run here, or were left out because they do not reach the changed code. They are listed as not run.

## What CI does with this change

From `.github/workflows/ci.yml`, `.github/ci/paths.yaml` and `compute-changes.py` (VERIFIED by reading):

- A pull request from a fork to `main` runs only the `dev` and `rust` suites upstream, and `rust` is
  lint-only (fmt and cargo-shear; no macOS, Windows or MSRV). `api_change.yml`, `codeql.yml` and
  `zizmor.yml` also run on the pull request.
- The push to the fork runs every regular suite, except macOS, Windows and Miri. Actions must be
  enabled in the fork first. The result is mirrored as the informational `CI (fork)` check.
- The merge queue runs every suite except Miri, including macOS and Windows. This is the gate.
- Miri is not a pull request check. It runs daily at 03:17 UTC and on demand. A failure would open an
  issue after merge, so it still matters.

## How it was run

- Own worktree, toolchain 1.100.1 from `rust-toolchain.toml`, `CARGO_BUILD_JOBS=2`,
  `CARGO_INCREMENTAL=0`, `RUSTFLAGS="-C debuginfo=1"` (the CI value). Host is not the `amd64/rust:1` container.
- Tools at the versions CI pins, SHA-256 checked against the install-action manifests: typos 1.37.0,
  cargo-shear 1.14.1, cargo-semver-checks 0.52.0, cargo-audit 0.23.0, cargo-nextest 0.9.152.
  hawkeye 7.3.0 and cargo-msrv 0.19.6 have no manifest at that commit, so I used the latest release.
- Test data submodules were fetched at the pinned commits into scratch and passed by environment variable.
- Times are wall clock on a busy shared machine and are indicative only.

## Results

All rows VERIFIED (exit code 0) unless marked otherwise.

| CI job | Command | Result | Time |
|---|---|---|---|
| rust / Lint | `cargo fmt --all -- --check` | pass | 6 s |
| rust / Unused dependencies | `cargo shear --deny-warnings` (workspace, `arrow-pyarrow-testing`, `arrow-pyarrow-integration-testing`) | pass, 3 runs | 3 s |
| dev / Typos | `.github/ci/scripts/typos_check.sh` | pass | <1 s |
| dev / License headers | `hawkeye check --fail-on-unknown` | pass, 898 files | <1 s |
| dev / Markdown format | `npx prettier@2.3.2 --check ...` (CI uses `--write` then `git diff`; Node 22 here, 14 in CI) | pass | 3 s |
| ci / Select suites | `python3 .github/ci/scripts/check-ci-config.py` | pass, 8 tests | 1 s |
| ci / Select suites | `node --test .github/ci/scripts/test-fork-ci-status.cjs` | pass | 1 s |
| audit | `cargo-audit audit` | pass; 3 allowed warnings, lock file unchanged by the branch | 5 s |
| arrow / Clippy | `cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings` | pass | 31 s |
| arrow / Clippy | `cargo clippy -p arrow --all-targets --all-features -- -D warnings` (includes the benchmark) | pass | 139 s |
| all Clippy jobs, as one command from AGENTS.md | `cargo clippy --workspace --all-targets --all-features -- -D warnings` | pass | 171 s |
| arrow / Test | `cargo test -p arrow-ord --all-features` | pass, 278 unit + 7 doc | 95 s |
| arrow / Test | `cargo test -p arrow` | pass | 122 s |
| arrow / Test | `cargo test -p arrow --features=force_validate,prettyprint,ipc_compression,ffi,chrono-tz` | pass | 103 s |
| arrow / Test | same plus `jiff` | pass | 78 s |
| arrow / Test | `cargo test -p <crate> --all-features` for arrow-row, arrow-cast, arrow-json, arrow-cmp, arrow-select | pass | 46, 84, 68, 17, 21 s |
| arrow / Test | `cargo test -p arrow-integration-testing` | pass | 139 s |
| arrow / Test | the four `cargo run --example ...` commands | pass | 88 s |
| arrow / Test Release Mode | `cargo test --lib --tests --release -p arrow-ord` with `-C target-cpu=native` | pass, 278 | 525 s |
| arrow / Check Compilation | the eight `cargo check -p arrow ...` commands | pass, 8 runs | 79 s in all |
| arrow / Build wasm32 | `cargo build -p arrow --no-default-features --features=json,csv,ipc,ffi,jiff --target wasm32-unknown-unknown` | pass | 98 s |
| arrow / Build wasm32 | `cargo build -p arrow --no-default-features --features=json,csv,ipc,ffi --target wasm32-wasip1` | pass | 43 s |
| arrow_flight / Test | `cargo test -p arrow-flight --all-features` | pass | 146 s |
| rust / MSRV | `cargo msrv verify --manifest-path ./arrow-ord/Cargo.toml --output-format=json` | pass on 1.88.0 | 18 s |
| rust / MSRV | same for `./arrow/Cargo.toml` | pass on 1.88.0 | 11 s |
| docs | `cargo +nightly doc --document-private-items --no-deps --workspace --all-features` with CI's `RUSTDOCFLAGS` (`-Dwarnings ...`), nightly 2026-12-25 | pass | 142 s |
| API changes | `cargo semver-checks check-release --baseline-rev 11f2fdb6 --release-type minor --all-features`, limited to `-p arrow-ord -p arrow` | no semver update required | 98 s |
| miri (daily) | nextest, `-E "test(sort_sliced_list)"` | pass, test takes 9.2 s | 37 s |
| miri (daily) | nextest, `-E "test(/^sort::tests/)"` | 39 run, 39 passed (one by timeout, see below) | 307 s |

Extra checks that CI does not run in this form:

| Check | Result | Time |
|---|---|---|
| `cargo bench -p arrow --features test_utils --bench sort_kernel -- --test "list"`: the six new benchmarks each run once | pass | 388 s |
| Benchmark commit alone: fmt, clippy on `sort_kernel`, and the six benchmarks once | pass | 4, 63, 103 s |
| `cargo check -p arrow-ord --tests` for `x86_64-pc-windows-msvc` and `aarch64-apple-darwin` (type check only) | pass | 13, 14 s |
| Merge with upstream main as of today (`1ab61900`, two commits ahead of the pin): no conflict; fmt, arrow-ord clippy and tests, `sort_kernel` clippy | pass | 4, 16, 43, 79 s |

## Miri detail

- Flags as in `miri.sh`: `-Zmiri-disable-isolation -Zmiri-no-extra-rounding-error`, the repository's
  `default-miri` nextest profile (120 s limit; a test over the limit counts as passed).
- CI passes `--features ffi` across many crates. `arrow-ord` alone has no `ffi` feature, so I used
  `--features arrow-array/ffi`, which turns on the same code in its dependency.
- `test_sort_sliced_list` took 9 to 14 s in the last two runs and 38 s when the machine was
  overloaded. That is under the 1 minute guideline in CONTRIBUTING.md, so it needs no `cfg_attr(miri, ignore)`.
- `test_sort_list` is already ignored under Miri on main.
- `test_sort_list_of_booleans` hit the 120 s limit under load, which nextest counts as a pass. It is an
  existing test, and the branch does not make it slower: run to completion one after another, main took 54.4 and
  53.1 s of CPU and the branch 53.0 and 54.6 s, and all four runs passed.
- My first comparison for that test (`miri-base-booleans` in the logs) was invalid. Cargo reused the
  branch binary from a shared target directory. I threw it away and repeated it with separate directories.
- My first `cargo miri setup` failed with "detected a concurrent sysroot build with different settings":
  another process on this machine was building the shared Miri sysroot. A second run passed. It is not caused by the branch.

## Not run

- macOS and Windows tests (merge queue only): no such machine. Only the type check above.
- Integration suite (archery with other Arrow implementations, and PyArrow): needs CI's containers and builds.
- Parquet suite: tests, feature checks, wasm32 builds and PySpark. The workspace clippy run did compile
  all parquet targets with all features. `parquet` has no direct dependency on `arrow-ord`.
- arrow suite tests for crates whose Cargo.toml does not list `arrow-ord` (some reach it indirectly): arrow-buffer, arrow-data, arrow-schema,
  arrow-array, arrow-bit-utils, arrow-ipc, arrow-csv, arrow-avro, arrow-string, arrow-arith,
  arrow-integration-test. Also the extra `arrow-array/jiff` runs, and release mode for crates other than arrow-ord.
- arrow_flight: the default-feature and `--examples` test runs, and the vendored code check.
- MSRV for the other packages, and semver-checks for the rest of the workspace.
- Miri outside `sort::tests` in arrow-ord, and all other crates. CI splits that over 12 machines.
- zizmor and CodeQL: they scan workflow files only, and the branch changes none.

## Notes for the person submitting (not defects)

- Enable Actions in the fork before pushing. Otherwise the full suites run for the first time in the merge queue.
- Upstream main has moved two commits past the pin. The branch merges cleanly, so a rebase should be simple.

Logs: `/tmp/claude-0/s/710034618274/scratchpad/review-ci/logs/`, summary in `results.tsv` beside it.
