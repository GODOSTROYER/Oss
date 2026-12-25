# CALCITE-7903: independent verification

Verifier run 2026-12-25, from 00:50 UTC. VERIFIED = fetched or run by me. INFERRED = my reasoning.
Verdict: **confirmed on the technical facts and availability; demand, impact and benefit scores were too high.** Proposed total 53 (59 less 6), against the dossier's 61.

## a. Availability: "available" is right
- VERIFIED (Jira REST and HTML): Open, unassigned, 0 comments, last updated 2026-10-29, 2 watchers, 0 votes, no linked PR.
- VERIFIED: upstream main is still febe25f6.
- VERIFIED: commits on the volcano package and the Enumerable merge-join, limit and convention files, as far back as the shallow clone goes (June 2026). None fixes this.
- New PR searches: newest 25 open PRs; `collation` updated since Aug; `volcano` updated since June; `topdown` (first 25 of 32); `RelSet OR "join commute" OR memo` since Sept (first 25 of 31); `enumerable planning`, open; `author:joooger`. No competing PR.
- Jira text search (EnumerableMergeJoinRule, topdown.opt, TopDownRuleDriver, deriveTraits, enforcer): newest 40 of 146 hits read by title. No duplicate.
- Reporter: his dev@ mail of Oct 29 (read in full) claims only 7902. He said nothing about 7903 on PR #5372, which merged Dec 17.
- Closest open work: PR #3414 / CALCITE-5991 (same driver, open since 2023).

### Prior art the dossier does not cite
- CALCITE-4097 (PR #2051, fixed in 1.24.0): "Avoid requesting unnecessary trait request when deriving traits from child inputs". It added `disableEnforcing()` in `DeriveTrait.derive`, the same spot as option B, for the same kind of waste. Best precedent to cite.
- CALCITE-2970 (fixed): performance with abstract converters for EnumerableConvention. Haisheng Yuan objected there to a change that treated only the sort in the merge join rule because it "doesn't solve the issue fundamentally". The same objection could be raised against option A.
- CALCITE-3896 (PR #1953): the original top-down trait request design.

## b. Evidence: holds
Re-run with the existing class directories, topdown=true, commute=true, 4-table chain. One run each, shared machine, timings indicative:

| Variant | subsets | rels | sort enforcers from sorted input | planning wall s | process user CPU s |
|---|---|---|---|---|---|
| main | 2,953 | 80,812 | 56,792 | 10.3 | 12.8 |
| main, no merge join | 278 | 1,757 | 0 | 2.9 | 4.6 |
| A | 2,946 | 23,714 | 0 | 5.7 | 7.8 |
| B | 494 | 3,374 | 687 | 3.4 | 5.2 |
| A+B | 494 | 2,687 | 0 | 3.0 | 4.6 |
| default config (both flags off) | 182 | 749 | 0 | 2.2 | 3.6 |
| top-down only, commute off | 389 | 2,999 | 821 | 2.5 | 4.0 |

- Every count the dossier gives for these variants matches exactly. Costs are identical for main, A, B and A+B.
- I did not re-run 1.42.0, the CALCITE-4542 revert, the 5-table and star cases, or the JUnit suites.
- "17-18 s CPU" was measured under load; I saw 12.8 s. The gain including JVM start is about 2.8x here, not 3.4x.
- With top-down on but commute off, 4-table planning costs about the same as with default flags. Commute is what makes the problem visible at 4 tables.

### Attempt to break option B
Hypothesis: `derive` skips a rel that is already registered. If passThrough created the rel first, B's `passedThrough` set hides an order the input really delivers, and a cheaper merge join is lost.
- 30 plannings (three batches of 10 queries; many are variants of each other): inputs natively sorted DESC or with swapped keys, TOP-N parents placed before and after the join, both join inputs shared with those parents, nested joins.
- Result: **rows and CPU cost identical for main, A, B and A+B in all of them.** I could not break it.
- INFERRED reason: Enumerable factories such as `EnumerableFilter.create` compute collation from metadata, so the order is already native at creation. A third-party convention that does not do this could still hit the gap. This is the case to test and to raise with the reviewer.

### Limits of the evidence
- All synthetic: declared row counts, no data, chain and star joins. No TPC-H or TPC-DS memo numbers.
- The dossier's top-down suite has 27 failures on unpatched main, so it is a weak safety net. CI runs with top-down off.

## c. Maintainer interest: weaker than scored
- VERIFIED (full mail, Oct 28): Julian Hyde asked for a test case and a logged performance bug, before the issue existed. He also warned that a rule that looks useless for one query may be needed by another. No maintainer has replied to the issue or to the reporter's follow-up mail.
- No "won't fix" or priority downgrade found.
- PR #5449 (small trait/collation speedup) was closed unmerged in November.
- Only Konstantin Orlov gave substantive review on the driver PR #5344. Mihai Budiu said there that he does not know the planner well.
- Mihai Budiu, "State of the project 2026" (Nov 25): agents let people contribute with less knowledge of the project, which "shifts a lot of the burden on reviewers to preserve a sane architecture". Option B is that kind of change.

## d. Policy
- No exclusion found. My own search of the site, howto and .github found no AI rule in the repository. The "slop" thread is real (Julian Hyde, Sep 22, "Should we ban Frank?").
- The first public step (one short Jira comment, then wait) is right.
- **Correction: the dossier says no release manager for 1.43 was reported. That is out of date.** Zhen Chen is release manager and on Dec 23 proposed to freeze main on 12/26. Comment now if ready, but do not open a planner-search PR until 1.43.0 is out.

## e. Scores

| Criterion | Dossier | Mine | Why |
|---|---|---|---|
| Impact /18 | 5 | 4 | two non-default flags together; worst of it already fixed on main |
| Benefit /15 | 12 | 10 | exact memo reduction, but synthetic joins and throw-away patches; time gain about 3x with JVM start |
| Depth /12 | 11 | 11 | |
| Demand /12 | 6 | 4 | rubric caps at 5 when no maintainer has spoken on the issue |
| Reproducibility /10 | 10 | 10 | |
| Feasibility /10 | 9 | 8 | B needs expert review and a compatibility argument |
| Ownership /8 | 6 | 5 | few reviewers for this area |
| GSoC /7 | 1 | 1 | not re-checked |
| Portfolio /5 | 5 | 4 | niche configuration |
| Reviewability /3 | 2 | 2 | |
| Subtotal | 67 | 59 | |
| Penalties | -6 | -6 | unclear interest -3, compatibility -3 |
| **Total** | **61** | **53** | |

Side note: `core/build/resources/test/saffron.properties` in /home/user/upstream/apache__calcite still has top-down switched ON from the dossier's test run. The source file is back to `false`. Rebuild test resources before trusting any test run there.
