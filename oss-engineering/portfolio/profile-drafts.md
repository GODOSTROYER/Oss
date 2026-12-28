# Profile drafts

Wording to adapt later, in the owner's own words. **As of 2026-12-27, no submission or merge is recorded. Only draft A1 can be used if its personal condition is met.**

How to use this file:

1. Check the condition above the draft against [contribution-log.md](contribution-log.md).
2. If it is not met, do not use the draft, not even with "coming soon".
3. Replace every `<placeholder>`. If you cannot fill one from a public link, delete that part of the sentence.
4. Read section D last.

These drafts are for a profile or CV. **Do not paste them into a GSoC proposal.** Google's FAQ says: "Do not Use AI to write your proposal" ([FAQ](https://developers.google.com/open-source/gsoc/faq)). The owner writes that text alone.

## A. GitHub profile paragraph

**A1. Condition: true once the owner has personally started reading and building the arrow-rs code.** Makes no contribution claim.

> I am learning performance engineering for columnar data systems in Rust, and I am currently working through the Apache Arrow Rust codebase, mainly \<area you are actually reading>. Background: \<one factual line about you>.

**A2. Condition: use only after the first arrow-rs pull request has the status Merged.**

> I work on performance in Apache Arrow Rust. My first merged change makes sorting of sliced list arrays rank only the values each slice uses: \<link to merged pull request>. I use AI tools for parts of this work, say so in the pull requests, and review and test what I submit.

Check the middle sentence against what was really merged. The design may change in review, or ListView may be split off.

**A3. Condition: use only after several changes are Merged and at least one review led to a change by its author.**

> I contribute to Apache Arrow Rust, mostly on \<kernels or crates>: \<link to a search of my merged pull requests>. I also review performance changes, for example \<link to one review comment and what it found>. I use AI tools for parts of this work and disclose it where the project asks.

## B. CV bullet patterns

**B1. Condition: the pull request is Merged, and the number appears in it with its benchmark and machine.**

> Changed sorting of sliced list arrays in Apache Arrow Rust so that it ranks only the values each slice uses; \<measured speed-up from the merged PR> on \<benchmark name> with \<number of slices, rows, machine>. \<Link to merged pull request>. AI-assisted, disclosed in the pull request.

- Keep the words "sliced list arrays". The design expects no gain for arrays that are not sliced ([DESIGN.md](../investigations/arrow-rs-sort-sliced/DESIGN.md)).
- Add "released in \<version>" only when that release's changelog lists the change.
- If the problem is described as found by profiling, say "found with AI-assisted profiling". Agents ran the profiling that found it.

**B2. Condition: the review is public, the owner wrote it, and the author changed something because of it.**

> Reviewed \<number from a GitHub search on the day of writing> performance pull requests in Apache Arrow Rust; found \<what: a slower input, a missing test, a bug> in \<link to review comment>, fixed by the author before merge.

If the pull request was not merged, drop "before merge".

**B3. Condition: the owner ran the check on their own machine and the vote email or benchmark comment is public.**

> Verified \<project> release candidate \<version> on \<operating system, CPU> and cast a non-binding vote with results: \<link to mailing list post>.

For a benchmark on someone else's change:

> Measured \<pull request> independently on \<CPU>; result: \<what it showed, including any slowdown>. \<Link to comment>.

## C. Outline for a short technical write-up of the sort fix

**Condition: publish only after the pull request is Merged.** The owner writes the text. If the change is rejected, a write-up can still be honest, but the title and ending must say so.

Working title: Why sorting a slice cost as much as sorting the whole array

| Part | Content | Where it comes from |
|---|---|---|
| 1. The symptom | One array, sorted whole and then in k slices. The memory requested grows with k. The fixed-size list and integer controls stay flat | [sort.md](../investigations/arrow-rs-hunt/results/sort.md); rerun at the baseline commit of the merged change |
| 2. How a sliced list is stored | A slice keeps the parent's whole child array. Only the offsets are cut. One small diagram | [DESIGN.md](../investigations/arrow-rs-sort-sliced/DESIGN.md), plus the Arrow format documentation |
| 3. The cause | `sort_list` and `sort_list_view` call `child_rank(array.values())`, so each slice ranks the full child. A fixed-size list slices its child, so it is not affected | DESIGN.md; link the source line at a fixed commit |
| 4. Similar earlier fixes | Issue and fix: `RowConverter` for lists (#7993, #7996) and for dictionaries (#11901, #12043), `concat` (#11885, #12008) | [landscape report](../investigations/arrow-rs-sort-sliced/landscape/REPORT.md), section 3; reread each link before citing |
| 5. Options | Rank only the visible span; gather the used values; compare lists directly. Why the first was chosen | DESIGN.md; replace with what reviewers actually agreed |
| 6. The fix | \<Short extract from the merged code> | the merged pull request |
| 7. How it was checked | Same sorted values, empty and null rows, offset bounds, and measured overhead on unsliced input | \<tests and benchmark in the merged pull request> |
| 8. Results | \<Table from the merged pull request, with machine, commands and noise> | the merged pull request |
| 9. What it does not fix | See below | DESIGN.md and the profiling report |
| 10. Credits | Reviewers by name if they agree; what AI tools did; what the owner did | the pull request thread |

Limits that part 9 must state, unless the merged change differs:

- The [narrower proposal](../implementation/arrow-rs-sort-sliced/list-only/) leaves all ListViews unchanged. Version 4 has a measured slowdown on mixed empty rows and offers no benefit to a ListView whose rows span the whole child.
- A sliced List whose null rows hide non-empty ranges still ranks those hidden elements.
- Dictionary arrays are a separate problem and are not covered.
- The order of equal rows may differ, because the sort is unstable.
- The [downstream study](../investigations/arrow-rs-sort-sliced/downstream/REPORT.md) found a narrow path to this sort in DataFusion 56. It gives no general speedup for SQL `ORDER BY`.

Do not use as results: the "ms fixed" and "bytes fixed" columns of the profiling report. They come from compacting data outside the kernel, on a busy shared machine, not from a patch.

## D. Claims that must never be made

| Never claim | Why | Say instead |
|---|---|---|
| Submitted, open or closed work as merged or accepted | It is false and one click disproves it | The status word from the log, with the link |
| "Six performance bugs fixed in Arrow" or "16 issues solved" | Research and local testing establish no upstream fix | Nothing, until there is a public item |
| Research, dossiers or prototypes as contributions | No project received them | "Independent study", or nothing |
| A number that was not measured, or was measured on something else | Example: 91.7x is the growth in **bytes requested** at 128 slices, not a speed-up | The number from the merged pull request, with benchmark and machine |
| A lab number without its conditions | The gain exists only for some inputs | Number, input, machine and what got slower |
| Figures that are out of date or that a later check corrected | Example: the "~170x" in the CALCITE-7903 title is the reporter's figure for 1.42.0. Main already used about 6x less CPU for that query in the [dossier](../research/dossiers/calcite-7903.md)'s runs | The figure in the `.verify.md` file where it has one, or none |
| Work done alone or by hand when AI helped | Several projects require disclosure, and you may be asked to explain the work | "AI-assisted, disclosed in the pull request" |
| "I found this by profiling" for work agents ran | Someone else's work under your name | "Found with AI-assisted profiling; I reproduced it on \<machine>", once you have |
| A review or comment written by an agent as your own judgement | It misleads the people who rely on it | Post only what you checked yourself |
| "First to discover" | Searches found no report. That is not proof there is none | "I found no earlier report" |
| "Endorsed by" a maintainer because they reviewed or merged | A merge is not an endorsement of a person | A link to what they wrote |
| "Committer", "maintainer" or "reviewer" as a title | arrow-rs has no triage or reviewer role before committer (`apache/arrow` has a triage role only), and committers are announced publicly ([governance report](../research/raw/B-governance.md)) | "Contributor", after a first merge |
| A binding release vote | Only PMC votes are binding | "Non-binding vote" |
| "GSoC Contributor" before passing the programme | The FAQ says you "cannot claim the GSoC Contributor title or add it to your resume" until you pass | After acceptance only: accepted into GSoC with \<organisation> |

A test for any sentence: could a maintainer who knows the pull request read it and agree with every word? If not, change it.

Checked on 2026-12-25 against the workspace sources.
