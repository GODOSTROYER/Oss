# Landscape: sorting sliced List / ListView arrays in arrow-rs

Pinned commit `11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a`. Pages read 2026-12-25 UTC. Web research only; no builds, no timings taken.

**How pages were read.** GitHub pages went through WebFetch, which returns a model's summary, not raw HTML. Counts, dates and short quotes come from those summaries: treat quotes as "as returned by the fetch" and re-open the URL before repeating one publicly. Inline review threads marked resolved often did not render; noted per item. Commit data, file contents and PR diffs come from git (VERIFIED).

## Summary

1. No existing issue or PR found, open or closed, that reports or fixes this for `sort_list` / `sort_list_view`, or that reports whole-dictionary ranking in `sort_dictionary`.
2. One open PR touches `arrow-ord/src/sort.rs`: #12823. It does not touch the list functions. A trial 3-way merge had no conflicts. No open PR touches `rank.rs` or `sort_kernel.rs`.
3. Closest precedent for the exact fix: #11359 (arrow-cast, merged 2026-10-04), which uses the same span rule as our Option A for List and ListView. Closest precedent for the exact bug: #7993 / #7996 (RowConverter).
4. Main risk is not technical. Maintainers are closing PRs they take for AI spam, mostly from accounts opening many PRs in many repositories.
5. Recommendation: one short issue, then one PR with the benchmark as its first commit. Leave the dictionary case out of the PR.

## 1. Uniqueness

Searches at `https://github.com/apache/arrow-rs/issues?q=<query>`. A bare query returns issues and PRs, open and closed.

| Query | Results | Relevant |
|---|---|---|
| `child_rank` | 1 | #4613, introduced it (2023) |
| `sort_list` | 1 | #3986, unrelated cleanup |
| `sort_list_view` | 0 | |
| `sort_dictionary` | 2 | #3897 (closed 2023), #1218; neither on topic |
| `sliced list sort` | 13 | #7993, same class, RowConverter |
| `sort list slice` | 63, all 3 pages | #7993, #11901, same class, other kernels |
| `sliced sort is:issue` | 6 | #7993 |
| `rank child values` | 3 | #4613 |
| `sort dictionary large dictionary` | 71, all 3 pages | #11901, #12008, #10576, #7267 |
| `sort_to_indices list performance` | 0 | |
| `sort_to_indices` | 22 | none on topic |
| `sort_to_indices is:open` | 2 | #4545, #980 |
| `lexsort_to_indices list` | 7 | none on topic |
| `sort ListView` | 12 | #9341, #9347 (added the feature) |
| `sort in:title list` | 9 | none on topic |
| `sort in:title dictionary` | 16 | #10576, #7267, #980, #1048 |
| `rank in:title` | 17 | none on topic |
| `dictionary rank` | 14 | #11413, comparator, not sort |
| `label:performance sort list` | 45, both pages | #7993 |
| `visible list values offsets is:open` | 3 | none on topic |
| `is:open arrow-ord` | 13 | #12823, #12434 |
| `is:pr is:open sort` | 20 | #12823 |
| `is:pr is:open rank` | 3 | none in rank.rs |
| `sort_kernel is:open` | 3 | #12823; two only mention it |
| `is:pr is:open label:arrow-kernels` | 59, all 3 pages | #12823 |

One general web search (`arrow-rs sort_to_indices sliced ListArray ranks entire child values slow child_rank`) returned docs and source pages only.

Limits: search matches text, so a report in unusual words could be missed. GitHub Discussions, the mailing list and DataFusion's tracker were not searched.

Near misses, read:

- [#7267](https://github.com/apache/arrow-rs/issues/7267) (2025-03-11, closed): multi-column sort with a dictionary first. Different.
- [#10576](https://github.com/apache/arrow-rs/pull/10576) (2026-08-07, closed same day): counting sort for dictionary indices after ranking. Different change, but it is in `sort_dictionary` territory and was closed because it came from an agent account.
- [#4613](https://github.com/apache/arrow-rs/pull/4613) (merged 2023-08-04): moved list sorting onto ranks. tustvold said it "should be substantially faster, although I don't have benchmarks to quantify this." Slices not discussed.
- [#7992](https://github.com/apache/arrow-rs/issues/7992) (open, 2025-07-24): `values()` on a sliced list is a trap. alamb was supportive; tustvold opposed adding accessor methods. So do not propose a new public accessor in this PR.

Local history (VERIFIED, `git log`): the list code dates from #4613 / #4747 (2023) and #9347 (ListView, 2026-02-05). Since mid-2026 `sort.rs` had #9991, #10257, #10293, #10507, #10533, #10537, #10552, #10630, #10673, #10721, #11133, #12082; `rank.rs` had #10559, #10605, #12082. None changes `child_rank` or its callers.

## 2. Open pull requests

Method (VERIFIED): fetched all 246 `refs/pull/*/merge` refs and listed changed files. Navigation shows about 239 open PRs, and all 59 open `arrow-kernels` PRs were in the set.

| PR | Touches | Effect on us |
|---|---|---|
| [#12823](https://github.com/apache/arrow-rs/pull/12823) | `arrow-ord/src/sort.rs`, `arrow-ord/tests/lexsort_packed.rs` | none expected |
| [#7933](https://github.com/apache/arrow-rs/pull/7933) | `arrow-ord/src/cmp.rs` | none |
| [#9683](https://github.com/apache/arrow-rs/pull/9683) | `arrow/benches/lexsort.rs` | none |

**#12823** "perf(arrow-ord): pack fixed-width sort keys in lexsort_to_indices", by inSeas0n. Opened 2026-12-21, ready for review 2026-12-23, last activity 2026-12-24. No formal review; one comment, from Dandandan, who reproduced a gain, noted sorted input got slower, and suggested dictionaries use `rank(values)`.
Hunks in `sort.rs` against its base: line 11 (imports), 1007 and 1035 (`lexsort_to_indices`). The list functions are at 564-605, `child_rank` at 662, tests from 1226.
Trial `git merge-file` of a placeholder edit to `sort_list` and `sort_list_view` with that PR: 0 conflicts. The real patch could still conflict if it edits the import block.

**Watch:** [#12434](https://github.com/apache/arrow-rs/issues/12434) (open, assigned to Phoenix500526) plans to convert `sort.rs` tests to rstest. Its PR [#12435](https://github.com/apache/arrow-rs/pull/12435) was closed 2026-11-24 with "Closed temporarily." If reopened it will conflict with tests added to that module.

## 3. Precedents

| Fix | Issue first? | Opened -> merged | Approved by | Merged by |
|---|---|---|---|---|
| [#7996](https://github.com/apache/arrow-rs/pull/7996) RowConverter, sliced lists | [#7993](https://github.com/apache/arrow-rs/issues/7993), same day | 2025-07-24 -> 07-28 | alamb | alamb |
| [#11270](https://github.com/apache/arrow-rs/pull/11270) concat, visible span | no ("N/A") | 2026-09-28 -> 09-30 | alamb | alamb |
| [#11359](https://github.com/apache/arrow-rs/pull/11359) cast lists, visible elements | no ("N/A") | 2026-10-03 -> 10-04 | Jefffrey | Jefffrey |
| [#11360](https://github.com/apache/arrow-rs/pull/11360) take, sliced lists | no ("N/A") | 2026-10-03 -> 10-04 | Jefffrey | Jefffrey (queue) |
| [#12043](https://github.com/apache/arrow-rs/pull/12043) RowConverter, large dictionaries | [#11901](https://github.com/apache/arrow-rs/issues/11901), 2026-10-25 | 2026-11-03 -> 11-05 | Jefffrey | author, via queue |
| [#12008](https://github.com/apache/arrow-rs/pull/12008) concat, dictionary slices | [#11885](https://github.com/apache/arrow-rs/issues/11885), 2026-10-24 | 2026-10-31 -> 11-08 | jayzhan211 | jayzhan211 |
| [#12742](https://github.com/apache/arrow-rs/pull/12742) slice memory size, lists | no | 2026-12-16 -> 12-18 | Rich-T-kid | alamb |
| [#12184](https://github.com/apache/arrow-rs/pull/12184) minify kernel | [#7186](https://github.com/apache/arrow-rs/issues/7186) | 2026-11-11 -> 12-23 | Jefffrey (mbutrovich, codephage2020 also approved) | Jefffrey |

What each one teaches:

- **#7993 / #7996.** The issue states a use case first, then the cause. alamb asked for comments explaining the context, and before approving wrote "I think we need to add some tests as well prior to merging this PR" and "I still worry that this PR has no tests". Tests ([#7994](https://github.com/apache/arrow-rs/pull/7994)) and benchmark ([#8008](https://github.com/apache/arrow-rs/pull/8008)) were separate PRs. Current rules differ: the benchmark goes in the same PR, first commit. The sliced case led the results (16 to 26 times, author's machine).
- **#11359.** Same design as Option A. In `arrow-cast/src/cast/list.rs`, `list_visible_values` takes first to last offset, and `list_view_visible_values` takes lowest start to highest end over non-empty rows. The description calls the ListView span "an overestimate". Approved with no visible comments. Those helpers are private to arrow-cast. They skip empty rows but not null rows; the design note proposes skipping null rows too.
- **#11901 / #12043.** The issue gives time against dictionary size for the same rows, cites #7996, and shows a downstream effect (ClickBench Q33). The fix is gated (32K values and 4x rows). Three inline threads are resolved; their text did not render.
- **#11885 / #12008.** The most demanding review. jayzhan211 found the benchmarks "never reach the sparse path", asked for ratios on both sides of the threshold and a scattered-key case, and asked for tests that prove which path ran. This is what to expect for a dictionary change, because it needs a threshold. Also: the issue was assigned to someone else and the author later apologised for missing it.
- **#12184.** Reviewers asked for property tests, null-row checks, and `unsafe` only where benchmarks justify it. Not all threads rendered.

**Likely reviewer question.** `minify` has been on main since 2026-12-23 and arrow-ord already depends on arrow-select, so someone may ask why not call `minify`, or let callers do so. Answer to prepare (INFERRED): it copies the visible child, while slicing the child copies nothing.

## 4. Review climate

### Rules at the pinned commit (VERIFIED, quoted from the files)

`CONTRIBUTING.md`:

- "users without write access are limited to **3 open, non-draft PRs** at a time."
- "pull requests from forks to `main` run CPU-intensive tests on your fork using your fork's GitHub runners". Actions must be enabled in the fork before pushing.
- "If you need to add new benchmarks to cover your change, add them as the first commit of the same PR."
- "include a summary of the benchmark results ... in the PR description. Name the benchmark(s) the change targets".
- "State which part of the change produces the gain, for example by removing it and rerunning. Cover both well-predicted input (constant lengths, all valid) and poorly predicted input (random)". "Name the inputs that get slower and say whether real workloads are likely to hit them."
- "Only submit a PR if you are able to debug and own the changes yourself - review all generated code to understand every detail".
- "Be upfront about AI usage and summarise what was AI-generated".
- "Watch for AI's tendency to generate overly verbose comments, unnecessary test cases, and incorrect fixes".

`AGENTS.md`:

- "A PR merges as one squashed commit titled with the PR title, so it should do only what that title says."
- "Default to no comment. Comment only what the code cannot say".
- "Prefer the smallest change that keeps the gain, and do not add code tuned to the benchmark's data."
- Recheck issue assignees immediately before submitting. "I plan to contribute ... independently" on an issue counts as assignment to its reporter.

PR template: sections are Which issue does this PR close / Rationale for this change / What changes are included in this PR / Are these changes tested / Are there any significant user-facing changes / AI usage disclosure. On issues: "It is not necessary to raise an issue, but it is encouraged if it is a non-trivial enhancement/bug." On tests: "DO NOT simply paste a list of commands ran to verify the code". Delete the fork-CI notice after enabling CI.

The [Arrow developer guide](https://arrow.apache.org/docs/dev/developers/overview.html), which CONTRIBUTING.md links, adds: "AI agents should never tag or ping maintainers".

### What maintainers have said

[#11808](https://github.com/apache/arrow-rs/issues/11808) "[DISCUSSION] Overwhelming number of PRs" (alamb, opened 2026-10-22, open, 12 comments visible):

- Jefffrey, [2026-12-09](https://github.com/apache/arrow-rs/issues/11808#issuecomment-7551545654): "I'm just going to be active about closing such PRs which I assume are 100% AI spam". The signal he describes is several PRs from a "first time contributor" whose profile shows "100+ PRs opened to 75+ different repositories in the past week". He also says it is easy to focus on smaller PRs to get the queue down.
- alamb, [2026-12-15](https://github.com/apache/arrow-rs/issues/11808#issuecomment-7752328145): "I think it is a great plan".
- Rich-T-kid, [2026-10-24](https://github.com/apache/arrow-rs/issues/11808#issuecomment-6377892655): "I tend to prioritize PRs from regular contributors"; "I know I wont read through an issue/PR that is 100% AI generated".

Closures:

- [#12791](https://github.com/apache/arrow-rs/pull/12791) (2026-12-20): Jefffrey, "closing as i suspect its AI spam; please leave a human comment if this is not the case". That PR did disclose AI use.
- [#12615](https://github.com/apache/arrow-rs/pull/12615) (2026-12-12): same, also with disclosure.
- [#11286](https://github.com/apache/arrow-rs/pull/11286) (2026-10-30): alamb cited "a high volume of PRs across many repositories, opened very shortly after issues are filed" and "Maintainer review time is the scarcest resource in this project."
- [#10576](https://github.com/apache/arrow-rs/pull/10576) (2026-08-07): Jefffrey, "we dont have much interest in dealing with automated agent generated PRs".

Counter-examples, disclosed AI use and merged: #11270, #11359, #11360, #12184, #12401, #12742, #10630. Disclosure alone does not sink a PR, and alone does not save one. Several of these authors were already known to the project.

What the human should do: open it from their own account, write the text themselves, answer review comments personally and promptly, keep to one PR, and be able to explain why ranks from a subset preserve order. A first-time contributor's upstream CI waits for approval ([#12322](https://github.com/apache/arrow-rs/pull/12322), author's comment), so a green fork run matters.

## 5. Issue forms (VERIFIED, verbatim)

`feature_request.yml`: name "Feature request", type Feature, label `enhancement`

1. "Is your feature request related to a problem or challenge?" (required)
2. "Describe the solution you'd like"
3. "Describe alternatives you've considered"
4. "Additional context"
5. "Willingness to contribute" (dropdown): "The Apache Arrow Rust community encourages feature contributions. Would you or another member of your organization be willing to contribute to this feature?"
   - "I plan to contribute to this feature independently"
   - "I would like to contribute to this feature, but request guidance from the community"
   - "I cannot contribute to this feature at this time"

`bug_report.yml`: name "Bug report", type Bug, label `bug`

1. "Describe the bug" (required)
2. "To Reproduce"
3. "Expected behavior"
4. "Additional context"
5. "Willingness to contribute" (dropdown): "The Apache Arrow Rust community encourages bug fix contributions. Would you or another member of your organization be willing to contribute a fix for this bug?"
   - "I plan to contribute a fix for this bug independently"
   - "I would like to contribute a fix for this bug, but request guidance from the community"
   - "I cannot contribute a fix for this bug at this time"

`config.yml`: blank issues enabled; questions go to Discussions. Use the feature form: #7993, #11885 and #11901 did, and output is correct today.

## 6. Likely reviewers

INFERRED from who approved and merged recent arrow-ord PRs. There is no CODEOWNERS file under `.github`.

1. **Jefffrey** (Jeffrey Vo): approved #9347, #9991, #10559, #10605, #10630; merged four of those. On #9991: "could we double check the existing coverage and see if we need to modify them to ensure we have sufficient coverage", for both code paths. On #10559 he asked for the sibling type "for completeness", which favours covering List, LargeList, ListView and LargeListView together. He runs the `sort_kernel` benchmark bot himself.
2. **alamb** (Andrew Lamb): merged #9991 and #10293, reviewed #7996. Asks for tests, a comment giving context, and no slowdown of the common case (#12401).
3. **Rich-T-kid**: approved #10630, #10293 and #12742; wrote the dictionary fixes. On #10605 he asked for benchmarks to be split into their own PR; the November rule (#12406, his commit) replaced that.

Dandandan is active on sort performance (#12823, #7856, #7530) and may comment.

## 7. Framing advice

**Issue first, then the PR.** The template makes an issue optional, and four of the eight precedents had none. For a first-time contributor it is still worth it: it stays open if the PR is closed, and it shows the problem was understood. Choose "I plan to contribute to this feature independently". File it once the patch is ready, and do not file the dictionary issue at the same time.

**Titles.** Recent merged style is `perf(crate): what now happens`, lower case, no multiplier: "perf(arrow-row): avoid encoding oversized dictionary values" (#12043), "perf(parquet): compute dictionary array statistics from the values the rows reference" (#12401), "fix(arrow-cast): only cast visible elements for lists and maps" (#11359).

- Issue: "`sort_to_indices` on a sliced list ranks the whole child array, not just the slice's values"
- PR: "perf(arrow-ord): rank only the visible child values when sorting lists"

**Lead with**

1. The user-visible effect: sorting a small slice costs as much as sorting the parent's whole child.
2. One small table: fixed slice length, growing parent, before and after, plus the same rows unsliced. This is the shape #11901 used. Add bytes allocated.
3. Precedents, one line: #7996 fixed this for RowConverter, #11359 for casts.
4. The no-regression case: unsliced List and ListView, fixed and random lengths, with and without nulls.
5. The limit: a ListView whose rows point across the whole child gains nothing and pays one extra pass.

**Benchmarks.** `arrow/benches/sort_kernel.rs` has no list case (VERIFIED: no match for "list"). Add sliced and unsliced cases as the first commit and give its SHA in the description as `baseline.ref`.

**Tests.** Keep them few: slice at start, middle and end; empty and null rows; null rows with hidden payload; ListView with out-of-order and overlapping rows; compare with sorting an unsliced copy.

**Leave out**

- The dictionary case. At most one sentence. It needs a threshold and will draw a #12008-style review.
- A new public accessor (see #7992), `unsafe`, refactors of `sort_impl`, test-module clean-up.
- Speed-up multiples in the title, lists of commands run, long prose.
- Any claim about DataFusion, unless measured. #11885 and #11901 were persuasive partly because they showed a real query; whether a real workload sorts sliced lists this way is UNVERIFIED and is the weakest point of the case.

**Before opening:** repeat the searches in section 1, check #12823 and #12434, and enable Actions in the fork.
