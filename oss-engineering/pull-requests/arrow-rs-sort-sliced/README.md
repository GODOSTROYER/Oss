# Submission plan: arrow-rs sliced-list sort

Nothing in this folder has been posted. Every step below that touches GitHub is yours to do, from
your own account, after you have decided to do it. The drafts are starting points: arrow-rs
maintainers close pull requests that read as unreviewed AI output, and the project asks that the
author can explain every line.

## Files

| File | What it is |
|---|---|
| `issue-draft.md` | Draft of the issue to open first |
| `pr-description-draft.md` | Draft of the pull request description, in the project's template |
| `reproducer/` | Stand-alone program for the issue (uses the released `arrow` crate) |
| `../../implementation/arrow-rs-sort-sliced/` | The two diffs, proposed commit messages, commands |
| `../../benchmarks/candidate/arrow-rs-sort-sliced.md` | All measurements, method and raw-data locations |
| `../../reviews/arrow-rs-sort-sliced/SUMMARY.md` | Independent review findings and what was done about each |
| `../../learning/arrow-rs-sort-sliced-briefing.md` | What you need to know to defend the change |
| `CONTRIBUTION-REPORT.md` | Index of everything for this contribution, with the readiness assessment |

## Before anything public (your part, about half a day)

1. Read the briefing with `arrow-ord/src/sort.rs` open. Answer its ten questions without notes.
2. Apply the two diffs to a fresh clone (`implementation/.../README.md`), read the resulting diff
   line by line, and run the tests.
3. Run the reproducer and the eight benchmarks on your machine. Your numbers go into the issue and
   the pull request, not the ones measured in this workspace.
4. Rewrite the issue and the description in your own words. Delete every sentence you cannot
   vouch for.
5. Repeat the duplicate check the same day: search apache/arrow-rs issues and pull requests for
   `sort_list`, `sort_list_view`, `child_rank`, "sliced list sort", and look at the open pull
   requests that touch `arrow-ord/src/sort.rs` (on 2026-12-25 that was only #12823, which edits
   the lexsort path and merges cleanly with this change).

## Order of public actions

Each of these is a separate decision. None has been taken.

1. **Open the issue** (`issue-draft.md`). The project's template asks whether you intend to
   contribute; say yes. Do not ask to be assigned and do not mention or ping anyone.
2. **Wait a few days.** If a maintainer answers that the cost is acceptable or that callers
   should use `minify`, the pull request should not be opened as it stands; discuss first.
3. **Enable GitHub Actions in your fork**, push the branch (benchmark commit first), and check
   that the fork's CI run is green. CONTRIBUTING.md asks for this, and without it the full test
   suites run for the first time in the merge queue.
4. **Open the pull request** against `main` with the description, "Closes #<issue>". One pull
   request only; arrow-rs allows three open non-draft ones without write access, and this is a
   first contribution.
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
