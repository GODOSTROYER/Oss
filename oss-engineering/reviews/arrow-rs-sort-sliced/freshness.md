# Freshness review: sliced list sort (arrow-rs)

Checked 2026-12-25, 03:40 to 03:57 UTC. Branch `sort-sliced-list` (17495e6b) against `origin/main` at `1ab61900`.

**Verdict: still needed, no duplicate found, applies cleanly to the latest main. No findings.**

## 1. New commits on main (VERIFIED)

Two commits between 11f2fdb6 and origin/main; the last fetch, at 03:56 UTC, showed no more.

| Commit | Change | Files |
|---|---|---|
| e967b007 | #12628, `RunArray::try_new_with_fields` | `arrow-array/src/array/run_array.rs` |
| 1ab61900 | #12904, `ExtensionType::validate` required | `arrow-schema/src/extension/mod.rs`, `arrow-schema/src/field.rs`, `parquet/benches/row_group_index_reader.rs` |

None of these is `sort.rs`, `rank.rs`, `sort_kernel.rs`, `list_array.rs` or `list_view_array.rs`.

## 2. Applying to the latest main (VERIFIED)

`git apply --3way` of 0001-bench.diff, then 0002-fix.diff: both "Applied patch ... cleanly". The two files are then identical to the branch, and `git diff --check` is clean.

| Command | Result |
|---|---|
| `cargo fmt --all -- --check` | pass |
| `cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings` | pass |
| `cargo clippy -p arrow --benches --features test_utils -- -D warnings` | pass |
| `cargo test -p arrow-ord --all-features` | pass: 278 unit tests (including `test_sort_sliced_list`), 7 doc tests |
| `cargo bench -p arrow --bench sort_kernel --features test_utils --no-run` | pass |
| built `sort_kernel` binary with `--test list` | the 6 new benchmarks run |

### Still needed (VERIFIED)

`sort_list` and `sort_list_view` on origin/main still call `child_rank(array.values().as_ref(), options)` (lines 571 and 591). Bytes allocated by one `sort_to_indices` call on a 1024-row slice, 4 Int32 per row, counted by a test allocator:

| Parent rows | origin/main | with the fix |
|---:|---:|---:|
| 4,096 | 229,432 | 82,088 |
| 65,536 | 3,178,552 | 82,088 |
| 1,048,576 | 50,364,472 | 82,088 |

List and ListView gave the same numbers. This probe has no nulls, and its ListView rows are in order. The first index returned was the same before and after in every case; the probe does not compare the rest.

## 3. Duplicates

None found. GitHub pages were read through a fetch tool that returns a model's summary, so counts and titles are as summarised. Bare queries return issues and pull requests, open and closed.

arrow-rs:

| Query | Results | Relevant |
|---|---:|---|
| `sort_list` | 1 | no (#3986) |
| `sort_list_view` | 0 | |
| `child_rank` | 1 | #4613, which introduced it |
| `sliced list sort` | 13 | #7993, same class, RowConverter, fixed |
| `sort_to_indices slice` | 4 | no (#12877, #4746, #4473, #506) |
| `ListView sort` | 12 | #9341 / #9347 added the feature |
| `rank values slice` | 7 | no |
| `sort nested list slow` | 16 | no |
| `is:issue sort slice performance` | 4 | no |
| `sort "visible" list child` | 0 | |
| `sort created:>2026-12-20` | 5 | only #12823 touches sort.rs |
| `sort list updated:>=2026-12-20` | 5 | no |
| `arrow-ord created:>=2026-12-01` | 2 | #12823, #12615 (closed) |
| `is:pr is:open sort` | 21 | #12823 |
| newest 25 issues and newest 25 PRs | | none on topic, up to #12907 |
| Discussions: `sort list` | 1 plus a pinned post | no |

datafusion:

| Query | Results | Relevant |
|---|---:|---|
| `order by list column slow` | 272, page 1 read | none on page 1 |
| `sort list column performance` | 176, page 1 read | none on page 1 |
| `sort_to_indices list` | 3 | no |
| `sliced list sort` | 47, both pages | no |
| `is:issue sort list in:title` | 7 | #21041 and #25998, read below |
| `is:issue ListArray sort slow` | 5 | #21041 |
| `is:issue "order by" array column slow sort in:title` | 0 | |

One web search limited to github.com found no report of this problem.

Read because they looked close:

- arrow-rs #12877 (closed 2026-12-23) measures scratch memory in `sort_to_indices` for i64. The page summary says lists are not mentioned.
- arrow-rs #4746 (2023) is a wrong-order bug, not cost.
- arrow-rs #12325 (open overflow audit) lists arrow-ord sorting as unchecked. Nobody has claimed it.
- datafusion #21041 is about `array_sort` calling a kernel once per row. Closed.
- datafusion #25998 is wrong rows with LIMIT, in DataFusion's own code. Closed.

Every open PR with a GitHub merge ref was also checked by file (VERIFIED, 243 refs). Only #12823 changes `sort.rs`; none changes `rank.rs` or `sort_kernel.rs`. PRs without a merge ref would be missed: GitHub shows 236 open PRs, and some of the 243 refs may belong to closed ones.

## 4. Related work

| Item | State | Conflict now? |
|---|---|---|
| #12823, packed `lexsort_to_indices` keys | Open, head 84fddea8, no reviews, one comment (2026-12-24) | No. Trial merge with this branch is clean (VERIFIED). It edits `lexsort_to_indices`, not the list functions. |
| #12434, rstest refactor | Open, assigned to Phoenix500526 | No code of its own |
| #12435, its `sort.rs` pull request | Closed 2026-11-24, "Closed temporarily" | `sort.rs` auto-merges with this branch. `Cargo.toml` and `Cargo.lock` conflict, but they conflict with plain main too. |

- The merge with #12823 was checked for text conflicts only. Building and testing the merged tree was blocked by the session's permission system and was not done.
- Each of the 243 merge refs was also merged with this branch: none conflicts because of this branch. 66 already conflict with current main.
- #12889, #12890 and #12896 (open) change `minify`, which the "unsliced" benchmarks use to build their input. If they merge, those inputs may change (INFERRED). Nothing to do now.

## 5. Checks that would run (VERIFIED by reading; not run)

**Fork, on push** (`ci.yml` selects every suite for a fork push):

- Select and validate CI suites
- arrow: Test, Test Release Mode, Check Compilation, Build wasm32, Clippy
- arrow-flight: Test, Verify Vendored Code, Clippy
- parquet: Test, Check Compilation, Build wasm32, PySpark Integration Test, Clippy
- integration: Archery test With other arrows, Pyarrow C Data Interface (pyarrow 15, 16, 17)
- audit: Audit
- dev: License headers, Markdown format, Spell Check with Typos
- rust: Lint (cargo fmt), Check unused dependencies, Verify MSRV (1.88). macOS and Windows are skipped in forks.
- docs: Rustdocs are clean
- Required Checks

**Upstream, on a pull request from a fork:**

- `ci.yml`: Select and validate CI suites; the three dev jobs; Lint (cargo fmt); Check unused dependencies; Required Checks
- `api_change.yml`: Detect API changes (not on drafts), then `dev_pr.yml` Label API changes
- `codeql.yml`: Analyze Actions
- `zizmor.yml`: Run zizmor
- `fork_ci_status.yml`: Mirror the fork run, which reports `CI (fork)`; informational only

**Merge queue:** all `ci.yml` suites, including Test on Mac and Test on Windows. `Required Checks` is the required status, with one approving review.

**Not on pull requests:** Miri (daily and manual). It covers arrow-ord, so the new test would run there after merge.

**Label bot:** by path, `arrow-core` and `arrow-kernels`.

The step that lints the benchmark is `cargo clippy -p arrow --all-targets --all-features`, in the arrow Clippy job.

## Not checked

- Building or testing the tree merged with #12823 (blocked, see section 4).
- `cargo clippy -p arrow --all-targets --all-features`. It was in the same blocked command and was not run separately.
- Workspace tests, MSRV, typos, docs, semver, wasm and Miri: outside this lens.
- GitHub's API: `gh` was refused for this repository. One direct search-API request was then sent, was rejected as malformed (HTTP 422) and returned no data; no more were made.
- DataFusion pages past the first for the two broad queries; the Arrow mailing list and chat.
- Reports worded without any of the search terms.

## Before submitting

Repeat the `sort created:>...` search, and check #12823, #12434 and origin/main again: main moved by two commits in the hours before this review.

The worktree `/home/user/upstream/arrow-rs-wt/review-freshness` was left in place with both diffs staged on 1ab61900. Its build output was deleted, and so were the temporary refs used for the trial merges.
