# Status of GODOSTROYER/Oss

**Portfolio work paused on 28 December 2026.** The [handoff for all 24 proposals](review-queue/HANDOFF.md) lists six previously prepared owner reviews and 18 work items saved in progress. No builds are running. The Arrow status below concerns rank 1.

**Ready for owner review as of December 28, 2026.** Start with the
[Apache Arrow Rust contribution report](pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md).
I recommend reviewing the [List and LargeList pair](implementation/arrow-rs-sort-sliced/list-only/)
first. The version 4 proposal also changes ListView and misses its performance target.

The [inventory](research/repository-inventory.md) records 83 screenings across 81
distinct repositories. Of 46 leads, 16 had deep evaluations. An additional profiling
study found the active Arrow problem. The [ranked report](research/ranked-opportunities.md)
covers the candidates and reserves. The [contribution log](portfolio/contribution-log.md)
records no upstream issue, pull request or merge from this workspace.

## Where the work lives

GitHub listed the repository as public on December 27, 2026. At inspection its default
branch `main` was `b6d431a` with just a title. The actual work was on
[`claude/wonderful-bardeen-w20uau` at `89374c8`](https://github.com/GODOSTROYER/Oss/tree/89374c8f5d8026847206374b0a07a552d59bb110).
This handoff continues that history on the local branch `codex/finish-arrow-sort`.
Both remote heads were unchanged on December 28 at 02:54 UTC. At the same
check, [Arrow main](https://github.com/apache/arrow-rs/commit/aa1980e4f29f03b730d1448a38985508e10cfe28)
was still at the revision tested here. Arrow changes are stored as diffs.
No change was pushed to GitHub in this pass.

## What the last checkpoint left open

| Work | Result |
|---|---|
| Regenerate the missing benchmark report | [Original measurements](benchmarks/candidate/arrow-rs-sort-sliced.md) with 160 Criterion medians recalculated from raw samples, 928 harness summaries checked and the timing interruption explained |
| Investigate empty rows in ListView | [Repeat measurements](benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md) reproduce a slowdown on both source revisions. The follow-up tests five approaches to reducing that cost. |
| Validate the patch against newer Arrow | [Verification record](reviews/arrow-rs-sort-sliced/round2/verification.md) with test logs, source hashes, 400,000 randomized comparisons and a deliberately incorrect control |
| Address the measured regression | [Separate List and LargeList change](implementation/arrow-rs-sort-sliced/list-only/) with [test results](reviews/arrow-rs-sort-sliced/round2/list-only.md) and its own [issue and PR draft](pull-requests/arrow-rs-sort-sliced/list-only-draft.md) |
| Review documents and figures | [Round 2, part 2](reviews/arrow-rs-sort-sliced/round2/documents.md) documents corrections and the local evidence score |
| Reconcile status and prepare the owner handoff | [Report](pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md), [submission plan](pull-requests/arrow-rs-sort-sliced/), [briefing](learning/arrow-rs-sort-sliced-briefing.md), [ranked research](research/ranked-opportunities.md) and [log](portfolio/contribution-log.md) |

## What matters for the decision

- The baseline ranks a parent array's entire child for every slice. For one measured
  Int64 List slice with 4,096 of 262,144 rows, version 4 reduced requested bytes from
  21,139,088 to 461,860. In the original ten rounds the four sliced cases improved
  by 98.4–98.8% at the median paired ratio.
- The four-type patch misses the original performance target on some **unsliced**
  ListViews. With half the rows empty in shuffled positions, every pair was slower
  on both builds. On newer main the median increase was 24.7%, or 55.7% with a limit
  of one. A positive limit still ranks the child. A separate row-count cutoff
  helped on short children, but a scan of 4,096 rows using all 4,097 child
  values still cost 15.9–17.8% at the median with a limit of one.
- The [List and LargeList alternative](implementation/arrow-rs-sort-sliced/list-only/)
  leaves the ListView path untouched and preserves compact List allocation counts.
  On the [two sliced List benchmarks](benchmarks/candidate/arrow-rs-sort-sliced-list-only.md),
  every one of 20 pairs improved. Median paired times fell **98.4% and 98.5%**.
  A separate List and LargeList allocation probe measured **97.82% fewer bytes
  requested** with one additional allocation. The one-row List was slower in
  eight of ten pairs (median +3.3%). Small differences on this VM are uncertain.
- Apply just one pair. The same 8,912 workspace tests passed on each candidate,
  with 34 ignored. Both matched the baseline on the same 400,000 randomized arrays.

## Resume from the repository root

The evidence checks use Python 3.10+ and the standard library. They read the archives
and regenerate the research files in a temporary directory. No upstream checkout
or network access is needed.

```bash
cd oss-engineering
python3 -m unittest discover -s benchmarks/scripts -v
python3 benchmarks/scripts/fill_report.py --check
python3 benchmarks/scripts/follow_up.py --check
python3 benchmarks/scripts/list_only.py --check
```

With a local Arrow checkout, [check all thirteen source trees without compiling](repositories/pins.md#check-the-patch-files-without-building-arrow).
To reproduce the results from source, see the [pins](repositories/pins.md),
[worktree checks](reviews/arrow-rs-sort-sliced/round2/list-only.md) and
[environment](benchmarks/environment/environment.md). Keep new results outside
the archive. Run one timed comparison at a time.

## Remaining work and ownership

1. **Owner review.** Read the selected pair, verify the ordering argument and rerun
   the tests and benchmarks. Decide which inputs and overheads you can defend.
   There is no evidence of human approval yet.
2. **Before upstream contact.** Refresh [ownership and duplicate checks](reviews/arrow-rs-sort-sliced/round2/documents.md).
   The owner chooses whether to open an issue, handles the discussion, enables fork CI,
   makes the commits and submits any pull request with an accurate AI disclosure.
   See [decisions D10 and D15](DECISIONS.md).
3. **Later engineering.** [Calcite](research/dossiers/calcite-7903.md) stays on hold
   until Arrow is in review. The [December 28 check](portfolio/contribution-log.md#1-active-work)
   found CALCITE-7903 open and unassigned. Recheck Jira and release status then. The
   [dictionary prototype](reviews/arrow-rs-sort-sliced/dict.md) needs a new threshold
   study after the List change merges. Other evaluated opportunities stay in reserve.
   DataFusion work needs a specific owner-directed task under D5.
4. **Personal planning.** The [GSoC roadmap](gsoc/preparation-roadmap.md) depends on
   eligibility, previous contributions, time available and a willing mentor. Keep
   personal answers outside this public repository. The [twelve-month plan](roadmap/twelve-month-plan.md)
   assumes ten hours per week. No programme participation or committership is guaranteed.
