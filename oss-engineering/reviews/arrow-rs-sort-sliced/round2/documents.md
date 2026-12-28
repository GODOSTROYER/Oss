# Round 2, part 2 · Evidence and document review

**December 27–28, 2026.** Codex audited the version 4 package against the raw files,
the actual diffs and the upstream source. This was a single follow-up pass. The earlier
[independent AI reviews](../SUMMARY.md) have separate authors and dates. Human review
and upstream acceptance remain open.

## What was checked

| Finding | Resolution and evidence |
|---|---|
| The last checkpoint contained measurements but no finished report. | Rebuilt the [report](../../../benchmarks/candidate/arrow-rs-sort-sliced.md) from all ten paired Criterion rounds, all eight paired harness rounds, both instruction profiles and five reproducer outputs. |
| A restart made file dates and completion timestamps unreliable. | Used the [run log](../../../benchmarks/raw-results/arrow-rs-sort-sliced/run.log), completion markers and checkpoint. Reported the start and the interruption. The exact end of the original timing harness is unknown. |
| Old descriptions combined earlier code and timings. | Version 4 uses the first and last List offsets and a single ListView span over **all nonempty rows**, including null rows. The selected test has i32 offsets, no limit loop and four sort options. Wider offsets and limits are exercised separately. |
| The ranking and draft disagreed with the benchmark patch. | The first diff adds eight cases. The `list` filter selects exactly these at both checked revisions. The [PR draft](../../../pull-requests/arrow-rs-sort-sliced/pr-description-draft.md) uses all eight original results. |
| The original research described a quiet machine and a fixed compact slowdown. | The [canary](../../../benchmarks/raw-results/arrow-rs-sort-sliced/machine-steadiness/) contains 220 unpinned and 316 pinned readings. Every compact timing interval crosses parity. Counts and elapsed times are reported separately. |
| Instruction totals could miss the cost of unpredictable empty rows. | Added the [controlled comparison](../../../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md) with output checks, paired native timings and simulated branch events. The alternative implementations are separate from the two proposed diffs. |
| A fresh `arrow = "60"` build could resolve a different release. | Pinned the [reproducer](../../../pull-requests/arrow-rs-sort-sliced/reproducer/) to `=60.2.0` with its lockfile. The two standalone validation projects also include the locks used in the follow-up. |
| An interrupted run could reuse unrelated measurements. | The runner checks the arguments, worktree commits and executable digests. Incomplete Criterion pairs restart together on interrupted runs. The updated runner checks stored files on resume and refuses to overwrite damaged completed runs. The harness refuses mismatched measurement inputs. The wrapper takes an explicit output directory outside the archive. |
| The workspace described itself as private and its tracker predated the patch. | GitHub listed [GODOSTROYER/Oss](https://github.com/GODOSTROYER/Oss) as public. The [log](../../../portfolio/contribution-log.md) and [ranked entry](../../../research/ranked-opportunities.md) now say **Ready for owner review**. No submission is inferred from repository visibility. |

## Numerical audit

- Recomputed each of the 160 original Criterion medians from its 100 `times / iters`
  samples. All agreed with the stored estimates within relative tolerance `1e-12`.
  The report uses the median paired change. Subtracting the two independent column medians
  can give a different sign for the compact cases.
- On the second host, rechecked 160 more medians from 16,000 raw Criterion
  observations. All 40 sliced pairs improved. The compact variable-length ListView
  was slower in eight of ten pairs. Its median paired cost rose 5.0%.
- Validated 58 harness cases × 8 rounds × 2 sides = 928 stored medians and minima.
  Each record reports 41 samples. Those individual 41 readings were never archived,
  so only the stored summaries can be checked. The newer mixed-row experiment keeps each batch.
- Checked all 33 allocation cases for each binary against both original compilation
  profiles and the two fresh builds. Requested bytes and call counts are separate metrics.
  Neither is a measurement of peak resident memory.
- Kept the historical measurements of superseded versions only for the named
  implementation comparison. Downstream results use a different instrumented build.
- The [narrower implementation](list-only.md) has separate evidence. All 80
  Criterion medians matched the 8,000 raw observations. All 20 sliced pairs
  were faster. The 200 timing summaries cover another ten List inputs. The
  patch reproduced the List allocation savings in both compilation profiles. All nine ListView
  control cases had the same instruction count in both binaries. The alternating
  rows with limit one still showed a median timing increase of 11.1%, a reminder
  that short runs vary even without a source change to the measured kernel.
- The [source verifier](../../../repositories/pins.md#check-the-patch-files-without-building-arrow)
  reproduced thirteen Git tree IDs using a temporary index. It rejected a test
  edit to a copy of the List-only diff. The original checkout stayed unchanged.
- See the [verification record](verification.md) for the independently executable checks.
  Regenerate the ranked report through its source scripts. Editing only the rendered Markdown
  would lose changes the next time it is built.

## Upstream check

The [checked revision](https://github.com/apache/arrow-rs/commit/aa1980e4f29f03b730d1448a38985508e10cfe28)
is 20 commits beyond `11f2fdb6`. Comparing the two target files at the two revisions
produced an empty diff. [#12915](https://github.com/apache/arrow-rs/pull/12915) updated
Rust and [#12896](https://github.com/apache/arrow-rs/pull/12896) changed `minify`.
The original comparisons stay tied to the original pin.

The [60.3.0 release issue](https://github.com/apache/arrow-rs/issues/12244) closed
on December 26. The [tag](https://github.com/apache/arrow-rs/tree/f48bc8391a522ed95407f84bae34abffa0dc5cb9)
and the crates.io publication are newer than the original measurements. The
[released kernel](../../../pull-requests/arrow-rs-sort-sliced/reproducer/) is byte-identical
to the checked main snapshot. [#12742](https://github.com/apache/arrow-rs/pull/12742)
changed slice size accounting and is present in 60.3.0, so the downstream observations
on 60.2.0 should stay tied to that release. The [61.0.0 tracker](https://github.com/apache/arrow-rs/issues/10527)
was still open when checked.

GitHub issue and pull request searches on December 27 used the functions `sort_list`,
`sort_list_view`, `child_rank` and `sort_to_indices`, plus combinations of `sort` with
`sliced`, `ListView`, `ListViewArray`, `list view` and `child array`. An additional
search for `author:GODOSTROYER sort` in that repository returned no issue or pull request.
No matching fix surfaced. The December 25 [freshness review](../freshness.md) also
examined pull request merge refs. The follow-up did not repeat that entire sweep or search
mailing lists and Discussions. Search results can miss work in progress.

On December 28 UTC, a second check of `sort` activity since December 26 returned
five issues and nine pull requests. For example, [#12938](https://github.com/apache/arrow-rs/pull/12938)
works on concatenating byte views. Neither of the two open issues matching
`"sort_to_indices"` concerned ranking a sliced List, and there was no matching
open pull request. The author search was also still empty. Both items below
were still open.

- [#12823](https://github.com/apache/arrow-rs/pull/12823) changes the lexsort path in
  the same file. Its diff did not change either target list function when checked.
- [#12434](https://github.com/apache/arrow-rs/issues/12434) concerns test migration.
  It was assigned. Recheck for conflicts with the new test, and leave that work to its owner.
- [#7992](https://github.com/apache/arrow-rs/issues/7992) concerns access to underlying
  values. [#7996](https://github.com/apache/arrow-rs/pull/7996),
  [#11359](https://github.com/apache/arrow-rs/pull/11359) and
  [#11360](https://github.com/apache/arrow-rs/pull/11360) are related precedents.
  None supplies an issue number for this proposed change.

## Readiness assessment

The [original review summary](https://github.com/GODOSTROYER/Oss/blob/89374c8f5d8026847206374b0a07a552d59bb110/oss-engineering/reviews/arrow-rs-sort-sliced/SUMMARY.md)
left a quality score pending without defining a scoring scale. This assessment
counts the seven local evidence stages through **Ready for owner review** in the
[contribution log](../../../portfolio/contribution-log.md#5-status-words). Each receives
one point for a reviewable artifact. This is a local completeness check. The **56/100**
research score ranks opportunities and neither score predicts acceptance.

| Evidence stage | Evidence | Point |
|---|---|---:|
| Research only | [Landscape and prior art](../../../investigations/arrow-rs-sort-sliced/landscape/REPORT.md) and refreshed search above | 1 |
| Reproduced | [Released-crate program](../../../pull-requests/arrow-rs-sort-sliced/reproducer/) and two series of five runs on 60.2.0, plus a 60.3.0 check | 1 |
| Root cause identified | [Profile and controlled experiment](../../../investigations/arrow-rs-sort-sliced/repro/REPORT.md) | 1 |
| Prototype ready | [Benchmark and fix diffs](../../../implementation/arrow-rs-sort-sliced/), applied to both pins | 1 |
| Tests passing | [Unit, documentation and randomized comparisons](verification.md) | 1 |
| Benchmarks complete | [Original data](../../../benchmarks/candidate/arrow-rs-sort-sliced.md) and [follow-up](../../../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md), including slower inputs | 1 |
| Ready for owner review | [Contribution report, drafts and owner checklist](../../../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md) | 1 |
| **Local evidence** | **Owner review pending** | **7/7** |

### Engineering decision

**Hold version 4.** It passes the ordering checks, but fails requirement 2 of the
[design](../../../investigations/arrow-rs-sort-sliced/DESIGN.md#what-must-hold).
All ten paired sort timings were slower for compact shuffled half-empty ListViews
on each of the two revisions. A complete set of review artifacts does not resolve
that regression. A [separate review](list-only.md) covers the narrower option.

Remaining considerations include the extra work on compact and mixed inputs, the malformed
unchecked null-row case C1 and the optional dedicated empty-child test DT1.
Neither C1 nor DT1 produced a mismatch for valid input. No evidence here substitutes for
a human reviewer, an owner decision, fork CI or upstream feedback.
