# Independent review of the arrow-rs sliced-list sort change: findings and what was done

Private. Covers the change in `../../implementation/arrow-rs-sort-sliced/`.

## How the review was run

Round 1 (2026-12-25, 03:30 to 04:35 UTC): six reviewers worked separately, each in its own copy of
the code, and none was shown the implementers' notes before forming a view. Each P0 to P2 finding
was then given to a different agent whose task was to refute it. Reviewers and verifiers were AI
agents, on the worker model and effort the owner asked for; no human has reviewed the change yet. Reports are in this folder.

| Reviewer | What it did | Result |
|---|---|---|
| `correctness.md` | Read the change and its callers; own fuzzer with an oracle that never calls arrow's sort: 400,000 random arrays, 4 list types x 16 child types, 11.2 million kernel calls; 189,475 deliberately invalid arrays; Miri on x86-64 and i686 | No defect for valid arrays. Output indices byte-identical to the unfixed code. One optional P3 |
| `mutation.md` | Broke the code in 54 ways and ran the tests against each; judged the test for gaps and for excess | 2 real test gaps (1 P2, 1 P3); test about twice as long as needed (P3) |
| `maintainer.md` | Read both commits as a sceptical arrow-rs maintainer, against AGENTS.md, CONTRIBUTING.md and four precedent pull requests | Approve after changes: 1 P2 (same gap), 2 P3 |
| `freshness.md` | Fetched upstream main, applied both diffs to its tip, reran checks, repeated the duplicate search (23 queries), trial-merged every open pull request that has a merge ref | Still needed, no duplicate, applies cleanly. No findings |
| `ci.md` | Reproduced the CI jobs that a change to these two files triggers: fmt, clippy (workspace), tests with CI's feature sets, release-mode tests, wasm32 builds, MSRV 1.88, docs with warnings denied, semver check, typos, licence headers, Miri | All that could be run pass. No findings. macOS, Windows, integration and parquet suites not run |
| `dict.md` | Reviewed the separate dictionary prototype as a future pull request | Needs rework before it is proposed (see below) |

## Findings on the change, and their resolution

Version reviewed: `17495e6b`. Version after the fixes: `7d96ae01` (benchmarks `7271767d`).

| Id | Sev. | Finding | Verified? | Resolution |
|---|---|---|---|---|
| M1 / T1 | P2 | No test reaches the case where every list view row is empty; deleting `first.min(last)` left all tests green although such arrays would then panic | Confirmed by two verifiers (`verify-maintainer.md`, `verify-mutation.md`), who also showed that an all-null list view column reaches the same line | **Fixed.** The test now sorts a slice holding only the empty row. Deleting the line now fails the test |
| T2 | P3 | Passing the range end as the slice length in `sort_list` survived, because the test's child array had room after the slice | Reviewer ran it | **Fixed.** The child now ends right after the slice; that mutant now panics in the test |
| T3 | P3 | Test longer than needed: the i64 copy, the `limit` loop and the null+empty block catch nothing extra | Reviewer ran reduced copies against all mutants | **Mostly adopted.** i64 copy, limit loop and that block removed (67 lines to 56). The four option sets were kept, because they are the only test that catches a list view child ranked with the wrong null order (mutant V34) |
| M2 | P3 | Use `OffsetBuffer::first()` / `last()` as arrow-cast and arrow-select do; `last` is a misleading name for an exclusive end | Reading | **Fixed.** `sort_list` uses `offsets.first()` and `offsets.last()`; `sort_list_view` uses `min_offset` and `max_end`, the names `compute_list_view_bounds` in arrow-row uses |
| M3 | P3 | No constant-length list view benchmark, although list views are the path that gained work | Reading | **Fixed.** A `list_view<i64>[4]` pair (sliced and compact) was added: eight benchmarks, two shapes for each of the two code paths |
| C1 | P3 | The list view range includes null rows. A null row pointing far away widens the range; and an array that breaks the format in a null row (possible only through unchecked constructors or FFI) now panics where it used to sort | Reviewer ran 50,000 such arrays: 31,579 changed from sorted to panic | **Kept, documented.** Reading offsets and sizes straight through costs about a third fewer extra instructions per row than going through the list of valid rows (measured), and it is the rule both existing helpers use (`list_view_visible_values` in arrow-cast, `compute_list_view_bounds` in arrow-row). The format requires null rows to be in bounds, and the checked constructors enforce it. Listed under limitations in the pull request draft |
| T4 | P3 | Skipping empty rows is only a performance choice; without it the code is shorter and still correct, and no benchmark shows the gain | Reviewer ran it | **Kept, documented.** An empty row may have any offset; the format's own ListView example has one at offset 0, and arrow-cast writes offset 0 for empty rows when it narrows a list view. One such row in a slice would stretch the range back to the start of the parent's child. Both existing helpers skip empty rows for the same reason |

No P0 or P1 finding was raised.

## Checks on the revised code (`7d96ae01`)

Run by the orchestrator after applying the fixes:

| Check | Result |
|---|---|
| `cargo fmt --all -- --check` | pass |
| `cargo test -p arrow-ord --all-features` | pass: 278 unit tests, 7 doc tests |
| `cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings` | pass |
| `cargo clippy -p arrow --benches --features test_utils -- -D warnings` | pass |
| New test on the unfixed code (test hunks applied to the benchmark commit) | pass: behaviour is unchanged |
| 28 deliberate breakages (`harness/mutation/revised-code-mutate.py`) | 27 caught, among them the two former gaps and V34; the survivor removes the empty-row guard from the range loop, which only widens the range (`harness/mutation/revised-code-results.tsv`) |
| Implementer's differential check, 200,000 random arrays, 1,600,000 sorts, seeds 11 to 14 | 0 failures |
| Correctness reviewer's fuzzer rerun against the revised code, 400,000 arrays | 0 mismatches, 0 panics; index dump identical to the unfixed code's (same SHA-256, `23a5acb5...`) |

Round 2 results and the quality-gate score are added below once that round is complete.
