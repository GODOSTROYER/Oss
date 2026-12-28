# Independent review of the arrow-rs sliced-list sort change: findings and what was done

The independent reviews cover [version 4 and its predecessors](../../implementation/arrow-rs-sort-sliced/).
The narrower pair has a [separate verification record](round2/list-only.md).
[Round 2, part 2](round2/documents.md) completes the document and measurement review.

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

## Checks on version 3 (`7d96ae01`)

Run by the orchestrator after applying the round 1 fixes. Version 3 was later replaced by version 4
(two accessor lines differ); the checks on version 4 are in the next section.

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

## Round 2, part 1: the code (version 4, `e4a107be`)

2026-12-25, 06:03 to 07:05 UTC. Between the rounds the code changed once more (version 4): rows are
indexed through plain slices instead of the buffer wrappers, because measuring version 3 showed
that the wrappers cost 3 (list) and 6 (list view) instructions per row. Four reviewers, again
separate and each in its own copy of the code; the one P2 finding went to a verifier whose task
was to refute it. Reports are in `round2/`.

| Reviewer | What it did | Result |
|---|---|---|
| `round2/maintainer.md` | Read both diffs as an arrow-rs maintainer; own random test with an independent row comparison (200,000 arrays, 3.2 million sorts); 11 deliberate breakages; went through every round 1 finding | Approve. No defect. Two P3, both about the text around the change |
| `round2/checks.md` | Reran on version 4 every CI job that depends on the two files (fmt, cargo-shear, typos, licence headers, clippy for arrow-ord and arrow with all targets and features, tests with CI's feature sets, release-mode tests, eight `cargo check` commands, two wasm32 builds, MSRV 1.88, docs with warnings denied, semver check); Miri on the new test and on `sort::tests`; the new test on the unfixed code; both diffs on upstream main `1ab61900`; duplicate search by file over all pull request refs and 14 queries | All pass. Still needed, no competing work, applies cleanly. No findings |
| `round2/difftest.md` | Round 1 fuzzer against baseline and version 4: 1.2 million arrays in three runs, round 1 seeds included; a second program for 14 more child types and unsupported children (150,000 parents, 2.4 million calls); 189,475 invalid arrays; 76 deliberate breakages | 0 mismatches, 0 panics, index dumps byte-identical (round 1 seeds give round 1's SHA-256, `23a5acb5...`). 60 of 76 breakages caught; 15 survivors only widen the ranked range or are equivalent; 1 minor gap (P3) |
| `round2/overhead.md` | Reproduced every instruction count; built and counted four alternatives; explained the accessor effect from the generated code | Approve after changes: one P2 (cheaper closure form) |
| `round2/verify-overhead.md` | Tried to refute that P2 | Partly: the saving exists only in the default build profile and is zero with one codegen unit. Downgraded to P3, no code change recommended |

No P0, P1 or confirmed P2 finding.

| Id | Severity | Finding | Resolution |
|---|---|---|---|
| F1 | P2, after verification P3 | Holding the ranks as a slice in a `move` closure removes the remaining 3 instructions per list row | **Not done.** With one codegen unit version 4 and the proposal execute the same instructions; in the default profile the saving is 0.26% on ordinary rows. The form would need explaining and nothing else in the file uses it |
| R2-1 | P3 | The draft description did not mention the accessor change in `sort_list_view` and said the other lines "only shift indices" | **Fixed** in the draft: the accessor change and its effect are stated |
| R2-2 | P3 | Briefing, implementation notes, this summary and one bullet of the draft still described version 3 | **Fixed**: all four updated to version 4; the bullet about list views spread over the child now says they pay for the range pass |
| DT1 | P3 | No test sorts a list view whose child is empty (a breakage that starts `max_end` at 1 survives the tests and panics in the fuzzer) | **Not done.** The breakage is contrived, the natural wrong versions are caught, the randomized tests cover the case, and the project asks for few tests |

Two things from this round changed how the numbers are reported, not the code:

- Instruction counts per row depend on the build profile. arrow-rs sets none, so its benchmarks
  use Cargo's default (16 codegen units). With one codegen unit the list view overhead is 14 to
  16 instructions per row, not 7 to 9. Both are reported.
- Wall-clock timings of small inputs that are sorted repeatedly depend on what the branch
  predictor has learned, which varies with code placement
  (`../../investigations/arrow-rs-sort-sliced/predictor/README.md`). The original review used
  instruction counts to quantify this work. The later paired experiment found a timing
  penalty on mixed empty rows even when instruction counts fell.

## Round 2, part 2 · December 27–28, 2026

[Document review and scoring](round2/documents.md) and [test evidence](round2/verification.md)
complete the local assessment. **7/7 local evidence stages** are documented through
**Ready for owner review**. The scoring method is defined in the document review.
Codex performed this follow-up, which adds no human or upstream approval.

The [repeat measurements](../../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md)
found a 24.7% median slowdown for shuffled empty ListView rows on `aa1980e4`.
**Version 4 fails the design goal of avoiding unsliced regressions.** The four
follow-up ListView experiments are separate from that patch.

The [List and LargeList proposal](round2/list-only.md) avoids the affected kernel.
Its [measurements](../../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md)
show a 98.4–98.5% drop in median paired time on sliced Lists. Compact timing
ranges included changes in both directions. That pair also passed 8,912 workspace
tests and the same 400,000-array comparison. The earlier independent reviews
apply to version 4. The [contribution report](../../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md)
summarizes the decision and the remaining owner steps.
