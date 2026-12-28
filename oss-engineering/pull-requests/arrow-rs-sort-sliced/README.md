# Submission plan: arrow-rs sliced-list sort

Start with the [contribution report](CONTRIBUTION-REPORT.md). No upstream submission
has been made from this workspace. Review the changes and decide whether the benefits
justify the measured costs. The [Arrow contributor guide](https://github.com/apache/arrow-rs/blob/main/CONTRIBUTING.md#ai-generated-submissions)
asks the submitting author to understand, debug and own the change and to disclose AI use.

## Choose one scope

- **List and LargeList.** The [narrower draft](list-only-draft.md) covers one issue
  and one pull request. Use the [List-only pair](../../implementation/arrow-rs-sort-sliced/list-only/)
  and its [four benchmark cases](../../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md).
  This path leaves ListView sorting unchanged.
- **List and ListView with both offset widths.** The two version 4 drafts below describe
  the [original pair](../../implementation/arrow-rs-sort-sliced/). It has a repeatable
  unsliced ListView regression. Keep this material for discussion of the trade-off.

Review one pair at a time. Do not apply all four diffs or submit competing issues.

## Files

| File | What it is |
|---|---|
| [List-only draft](list-only-draft.md) | Issue and PR text for the narrower scope |
| [Version 4 issue](issue-draft.md) | Issue covering four array types |
| [Version 4 PR](pr-description-draft.md) | Wider proposal using the project's template |
| `reproducer/` | Stand-alone program for the issue (uses the released `arrow` crate) |
| `../../implementation/arrow-rs-sort-sliced/` | The two diffs, proposed commit messages, commands |
| [Measurements](../../benchmarks/candidate/arrow-rs-sort-sliced.md) | Original paired results, commands and raw data |
| [Follow-up](../../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md) | Newer main, mixed empty rows and sensitivity to implementation |
| `../../reviews/arrow-rs-sort-sliced/SUMMARY.md` | Independent review findings and what was done about each |
| `../../learning/arrow-rs-sort-sliced-briefing.md` | What you need to know to defend the change |
| `CONTRIBUTION-REPORT.md` | Index of everything for this contribution, with the readiness assessment |

## Owner review before submission

1. Read the [briefing](../../learning/arrow-rs-sort-sliced-briefing.md) with `arrow-ord/src/sort.rs` open. Work through the questions.
2. [Apply the selected pair in fresh worktrees](../../repositories/pins.md#recreate-a-pair-of-trees), read the resulting diff
   line by line, and run the tests.
3. Run the reproducer and all the selected benchmarks on your machine. Check mixed empty rows
   as well. Use your own numbers and explain the slower inputs.
4. Rewrite the issue and the description in your own words. Delete every sentence you cannot
   vouch for.
5. Repeat the [duplicate check](../../reviews/arrow-rs-sort-sliced/round2/documents.md)
   the day you act. Check the list sort functions, `child_rank`, symptoms and open changes
   to `arrow-ord/src/sort.rs`, including #12823 and the test migration in #12434.

## Order of public actions

Each of these is a separate decision. None has been taken.

1. **Open the issue** for the selected scope if you decide to proceed. The template asks
   whether you intend to contribute. Answer based on your actual plans. There is no need
   to request assignment or ping a maintainer.
2. **Allow time for feedback.** Discuss any concerns about `minify`, the extra scan
   or the scope of ListView support before opening the pull request.
3. **Enable GitHub Actions in your fork**, push the branch (benchmark commit first), and check
   that the fork's CI run is green. Arrow runs most CPU-intensive checks on the fork.
4. **Open one pull request** against `main`. Use a closing reference if the change
   resolves the entire issue. For a partial fix use a related-issue reference.
5. **Answer review yourself.** Likely questions and evidence-based answers are in the briefing,
   sections 14 and 17.

## What must be true when you submit

- You ran the tests and benchmarks yourself and the numbers in the text are yours.
- The "AI usage disclosure" section says plainly what the AI did and what you did. The project
  requires this, and so do your own rules for this work.
- The branch is rebased on current `main` and the two diffs still apply.
- No other pull request for the same problem has appeared.

## Not to do

- Do not push the scratch commits from this workspace; they carry an AI agent's authorship lines.
- Do not include the dictionary change. It is a separate, later proposal and its prototype needs
  rework (`../../investigations/arrow-rs-sort-sliced/dict/review/`).
- Do not quote the DataFusion measurements from the investigation in the pull request. They were
  taken on a shared machine with a modified build and are indicative only.
