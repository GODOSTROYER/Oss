# Twelve-month plan, 2027

Written 2026-12-25 (UTC). This is a plan. See the [contribution log](../portfolio/contribution-log.md) for actual upstream activity. The owner approves and performs every public action personally.

**Aim for December 2027:** several arrow-rs maintainers know the owner's name for careful reviews and honest measurements. An invitation to become a committer may or may not follow. It cannot be scheduled. Background: `roadmap/committer-path.md`.

**Labels.** *Verified* = in the sources. *Inferred* = our reading. *Assumption* = our guess. Every target and threshold in this plan is an assumption unless a source is given. File paths are relative to `oss-engineering/`.

## 1. Time budget

**Assumption: 10 hours a week, 44 working weeks, about 440 hours in the year.** The owner has not confirmed this.

| Activity | Hours a week | Why this much |
|---|---:|---|
| Reviewing and benchmarking others' pull requests (PRs) | 3 | One review with evidence |
| Own change (code, benchmark, replies to review) | 4 | One change in review at a time |
| Release check, triage, mailing list | 1 | One release a month, one issue a month |
| Reading the code base | 1.5 | Needed for both of the above |
| Private log | 0.5 | Evidence for later |

If the real number is different:
- **5 hours:** one review every two weeks, one own change every two quarters. Drop Calcite and DataFusion code for 2027.
- **15 to 20 hours:** two reviews a week. Keep one own change in review. Add Calcite code in Q3. Extra time goes to reviews first.

If time is short in a given week, do the review and skip the code.

## 2. Decide first: GSoC eligibility

This can change the first four months. The rules require "a student or a beginner to open source software development". Google's FAQ adds "Regular contributors to an open source project are not beginners." (`research/raw/G-program-2027.md`, section 2)

| Owner's situation | Effect on this plan |
|---|---|
| Student | Student status appears to be enough on its own (inferred). The FAQ is not fully clear for an experienced student. Ask Google if in doubt |
| Not a student, and GSoC matters | **The habits in this plan work against the beginner test.** Weekly activity is what makes someone a regular contributor. Ask gsoc-support@google.com before starting the weekly rhythm |
| Not a student, and GSoC does not matter | Follow the plan as written |
| Not a student, waiting for an answer | Work in one project only. No Calcite activity. Prepare locally |

- The FAQ still counts as a beginner someone with "a small number (<10) of issues or pull requests against various open source packages", and allows "Continued involvement in an open source project that you joined as part of GSoC preparation". Whether arrow-rs counts is unclear, since no Arrow project was found in GSoC 2024 to 2026 (`research/raw/G-org-history.md`). Name arrow-rs in the question to Google.
- Student status, public contribution count, earlier GSoC participation, country and age are all unknown. The owner must supply them.
- Google's advice is "NEVER submit a pull request without first contacting the org and reading their welcome guide." For arrow-rs, open an issue first and wait for a reply. That is our choice: arrow-rs itself encourages an issue but does not require one.
- This plan contains no proposal text. Google says "Do not Use AI to write your proposal". The owner writes it alone. At most two proposals are allowed.

## 3. Habits

Measure these. Do not count PRs.

| Habit | Target | Done means | Not done means |
|---|---|---|---|
| Substantive review | 1 a week, about 40 in the year | A specific finding, question or measurement, with commit and command | "LGTM", style remarks, or text written by an AI tool |
| Measurement on someone else's performance PR | 1 a month, counted within the reviews | Full table, hardware, Rust version, slower cases included | Only the winning rows |
| Release check | 1 candidate for each monthly arrow-rs release | A reply on the vote thread with platform and what was run | A bare +1 |
| Own work in review | At most 1 benchmark-backed change at a time | Issue first, benchmark as first commit, slower inputs named | A second PR to pass the time |
| Reply time | Answer review comments within 3 days | In the owner's own words | Pasted tool output |
| Triage | 1 issue a month | Reproduced, narrowed or linked to a duplicate | `take` without work |
| Private log | Every week | Link, what was checked, response | |

The projects' hard limit is 3 open non-draft PRs for people without write access. This plan stays at 1 on purpose.

arrow-rs held 10 release votes between 2026-10-11 and 2026-12-22, including patch releases for older versions (Arrow dev list archive). Checking all of them would use up the budget. One a month is enough.

## 4. The contribution sequence in arrow-rs

All five items come from our own profiling (`research/raw/C-arrow-rs-hunt.md`). No existing report was found for any of them on 2026-12-24. The search for items 1 and 2 was repeated on 2026-12-25 with the same result (`investigations/arrow-rs-sort-sliced/landscape/REPORT.md`). The [December 27 follow-up](../reviews/arrow-rs-sort-sliced/round2/documents.md) refreshed the check for item 1. Repeat searches on the day of filing. File one issue at a time, never all five.

| Order | Change | Evidence | What to settle first | Main risk |
|---|---|---|---|---|
| 1 | `sort_to_indices` ranks the parent's whole child array for each sliced List or ListView | Version 4 reduced requested bytes from 2.70 GB to 29.4 MB over 128 Int64 List slices | [Choose the scope](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md). Version 4 misses its unsliced performance target. Repeat the duplicate search before filing | Unstable ties, overhead on mixed empty rows and little saving on sparse views |
| 2 | Same function, Dictionary arrays: ranks every dictionary value for each batch | Real Parquet file, 40,000 distinct values: 692 ms, against 105 ms as plain strings | After the list fix merges, test [masking](../investigations/arrow-rs-sort-sliced/dict/review/) against direct ranking. The compaction prototype needs rework | Open PR [#12823](https://github.com/apache/arrow-rs/pull/12823) touches the same file, and a reviewer suggested ranking dictionaries there |
| 3 | `concat` of ListView copies every input's full child | 57 times the bytes at 128 slices | **Ask on an issue first.** The contributor adriangb is working on nearby code | The simple fix does not help hash repartitioning (inferred) |
| 4 | Extending run-end encoded arrays is quadratic | Time grows about 4 times per doubling of rows | Check open PR [#12852](https://github.com/apache/arrow-rs/pull/12852) for conflicts | Only matters on large batches. Few users (inferred) |
| 5 | `RowConverter` encodes full dense-union children | 59.5 times the bytes at 128 slices | Ask if anyone uses this path | Small audience. An issue alone may be enough |

- Byte counts are exact. Times were measured on a busy shared machine and are only indicative. Re-measure on a quiet machine before publishing any number.
- Do not claim that change 1 speeds up DataFusion queries in general. The [downstream investigation](../investigations/arrow-rs-sort-sliced/downstream/REPORT.md) used a modified build and covered a narrow set of inputs.
- If item 3 is waiting for an answer, do item 4 meanwhile. It looks small and self-contained (inferred, no fix has been written).
- arrow-rs wants new benchmarks as the first commit of the same PR. DataFusion prefers them in a separate PR.

**Steps for each change**
1. Repeat the search for existing issues and PRs. Check assignees.
2. File one issue: problem, small reproducer, measured effect. Written by the owner, with AI use disclosed.
3. Wait for a maintainer reply. If none comes in two weeks, keep reviewing. Ask once in Discord, without tagging people.
4. Open the PR only when the owner can explain every line and name the inputs that get slower.
5. Start the next item only when this one is merged, closed, or clearly waiting on others.

## 5. Quarter by quarter

### Q1: January to March. Become a familiar reviewer

| When | What |
|---|---|
| Before mid-January | Settle section 2. Subscribe to the dev lists. Set up a quiet benchmark machine. Turn on CI in the fork |
| January | Start the weekly review. File the issue for change 1. Verify the [arrow-rs 61.0.0](https://github.com/apache/arrow-rs/issues/10527) release candidate if available |
| Late January to February | Open the PR for change 1 if the issue gets a positive reply |
| February, March | Verify 61.1.0 and 61.2.0 (planned months, arrow-rs README) |
| By 2 February, 18:00 UTC | Organisation applications for GSoC close. DataFusion's participation is undecided ([#28223](https://github.com/apache/datafusion/issues/28223)) |
| 18 February, 18:00 UTC | Accepted organisations are published. Re-check targets and their AI policies |
| 15 to 30 March, 18:00 UTC | GSoC applications. **Pause own code for these weeks.** Keep only the weekly review |

Calcite in Q1 is one small step: request a Jira account and post one short comment on CALCITE-7903. The comment can go at any time. A planner PR must wait until 1.43.0 is out (`research/dossiers/calcite-7903.verify.md`). Skip it if section 2 says to stay in one project.

**Check at end of March:** about 10 reviews posted, 3 release checks, change 1 at least discussed.

### Q2: April to June. Depth in one area

- Continue the weekly review. Prefer PRs in `arrow-ord`, `arrow-select` and `arrow-row`, where the owner now knows the code.
- Change 2 (Dictionary sort). The benchmarks around the threshold are most of the work.
- Verify 62.0.0 (planned for April, arrow-rs README). Dates after April are unknown. Check the README.
- **DataFusion, first contact:** from April, make one of the weekly reviews each month a DataFusion PR. No code yet. Pick PRs that use arrow-rs kernels. If DataFusion joins GSoC 2027 and the owner wants to apply there, start this in January instead.
- GSoC results: 29 April. Coding starts 24 May. See section 6.

**Check at end of June (6 months):** use section 8. This is the first point where a judgement is fair.

### Q3: July to September. Second area, first DataFusion task

- Change 3 (ListView concat), or change 4 if change 3 is waiting.
- **DataFusion code may start now** if all of these are true:
  - [ ] At least one arrow-rs change has gone through full review.
  - [ ] The owner has read the DataFusion AI policy personally.
  - [ ] The owner has picked **one** specific task and studied it without a prepared solution.
  - [ ] A maintainer has shown interest in that task. DataFusion's [roadmap page](https://datafusion.apache.org/contributor-guide/roadmap.html) warns that without a supervising maintainer, large work "may remain unreviewed for a very long time".
  - [ ] It replaces the arrow-rs change for that period. It is not added on top.
- AI help on DataFusion is limited to steps the owner directs for that one task. No agent searches for tasks or prepares PRs there (`DECISIONS.md`, D5).
- Look at the quarter's roadmap issue and the `vNN-EPIC` labels to see what reviewers want.

**Check at end of September:** maintainers answer the owner's reviews. At least one area where the owner is asked.

### Q4: October to December. Consolidate, then Calcite

- Finish whatever is open. Then change 4 or 5 if still useful.
- **Calcite code, if the earlier comment got a reply.** Our estimate for the full fix is 8 to 12 full days, or 64 to 96 hours (`research/dossiers/calcite-7903.md`). At 4 hours a week that is 16 to 24 weeks. It does not fit beside arrow-rs work. Either:
  - pause own arrow-rs changes and do only the smaller fix (3 to 4 days, about 6 to 8 weeks), or
  - move the full fix to 2028.
- A reviewer may object that the smaller fix does not address the root problem (`research/dossiers/calcite-7903.verify.md`). Settle that on Jira before writing code.
- November: write a one-page private summary of the year from the log.

**Check at end of December:** section 8, then decide about 2028.

## 6. If a GSoC project is accepted

A standard project runs 12 weeks from 24 May. Medium is about 175 hours, or 15 a week. Large is about 350 hours, or 29 a week. (Hours and dates: `research/raw/G-program-2027.md`. Weekly figures: our division.) That is more than this plan's whole budget.

- Stop own arrow-rs changes from mid-May until final submission (16 to 23 August for a 12-week project).
- Keep one review every two weeks and one release check a month, if the hours allow.
- Move changes 3 to 5 and Calcite back by one quarter.
- Longer projects can end as late as 1 November. Then Q3 and Q4 are mostly GSoC.
- If the project is inside Arrow or DataFusion, it replaces the own-change hours. The organisation's AI policy is binding.

If the application is not accepted, nothing changes. The plan does not depend on it.

## 7. Where each community fits

| | Q1 | Q2 | Q3 | Q4 |
|---|---|---|---|---|
| arrow-rs | Reviews, change 1 | Reviews, change 2 | Reviews, change 3 or 4 | Reviews, finish |
| DataFusion (owner-led) | Read the list | 1 review a month | 1 chosen task, if conditions are met | Continue only if invited to |
| Calcite | Jira account, 1 comment, release check if timing fits | Answer replies | Answer replies | Small fix, if maintainers agree |
| Anything else | None | None | None | None |

A one-off fix elsewhere is fine if the owner hits a real problem. It should not be a habit. Andrew Lamb gives lower priority to accounts with PRs in more than 20 repositories in a month ([arrow-rs #11808](https://github.com/apache/arrow-rs/issues/11808), read through a summarising tool).

## 8. Is it working?

Look at 6 months and at 12 months. Single weeks say little.

### Good signs

| Sign | What it shows |
|---|---|
| A maintainer asks the owner to review something | The strongest sign available |
| An author changes a PR because of the owner's review or measurement | Reviews have substance |
| A maintainer cites the owner's comment when deciding | Trust |
| Someone suggests follow-up work | They expect the owner to stay |
| First response to the owner's PRs gets faster | Known name (compare in the log) |

### Warning signs and what to do

| Signal | Change |
|---|---|
| 8 reviews in a row with no reply from author or maintainer | Reviews are too small or on the wrong PRs. Switch to PRs a maintainer has asked about. Add measurements |
| Change 1 has no maintainer reply 6 weeks after the issue | Ask once in Discord. Then leave it, and choose the next item from what maintainers discuss |
| Change 1 is declined on its merits | Ask if the Dictionary variant is wanted before doing any work on it |
| Someone else opens a fix for one of our items | Review theirs and offer our measurements. Move to the next item |
| Under 5 hours a week for a month | Use the 5-hour version in section 1 |
| Reviews keep slipping while own code advances | Stop own code for two weeks |
| Arrow starts a "vouch" list or automatic closing of new contributors' PRs | Reviews first. Ask on the list how to be vouched for |
| 6 months, and no maintainer has engaged beyond routine replies | Reconsider the primary project. Compare DataFusion and Calcite using the log |
| 12 months, steady work, no invitation | Normal. Several examples took 13 to 43 months from first commit. Continue if the work is still interesting |

Do not use as signals: number of PRs, GitHub stars, contribution graph, or whether an invitation came.

## 9. Review dates

| Date | Question |
|---|---|
| 15 January 2027 | Is GSoC eligibility settled? Is 10 hours a week true? |
| 31 March | Did the weekly review happen in at least 8 of 12 weeks? |
| 30 June | Section 8. Stay, adjust or switch? |
| 30 September | Did DataFusion work take over? Is that intended? |
| 15 December | One-page summary. Plan for 2028 |

## 10. This week

- [ ] Answer the open questions in section 2 (student, contributions, earlier GSoC, country, age).
- [ ] Confirm or correct the 10 hours.
- [ ] Do the first review and the first release check. Steps: `roadmap/committer-path.md`, section 5. If the owner is not a student and wants GSoC, wait for Google's answer first.
- [ ] Read `investigations/arrow-rs-sort-sliced/DESIGN.md` and explain change 1 aloud without notes. If that fails, it is not ready to publish.

Checked on 2026-12-25 against the workspace sources.
