# CALCITE-7903: top-down planning of a 4-table join is slow with EnumerableMergeJoinRule

Investigated 2026-12-24 22:46 to 2026-12-25 00:49 UTC. Labels: VERIFIED (fetched by me), MEASURED (run by me), INFERRED, HYPOTHESIS, UNVERIFIED.
All timings come from a shared 4-vCPU VM at load 6-22 and are INDICATIVE ONLY. Memo counts were identical wherever I repeated a run, and are the evidence to rely on.

## 0. Bottom line

1. **Reproduced.** On 1.42.0 my counts equal the reporter's exactly: 137 sets, 2,953 subsets, 77,971 rels, 61,514 EnumerableLimitRule firings.
2. **The headline number is out of date.** On current main the memo is no smaller (80,812 rels), but planning takes about 17-18 s of CPU instead of 100-111 s. CALCITE-4542 (PR #5344, merged Dec 11) caused that: reverting only its two files on main brings back 100 s of CPU. Nobody has said so on the issue.
3. **Two root causes found, each confirmed by a throw-away patch.**
   - Cause A: the planner builds one Sort for every (delivered order, required order) pair. 56,792 of the 80,812 rels (70%) sort an input that is already sorted in some other order. EnumerableSort cannot use that, so these are redundant.
   - Cause B: an order that exists only because one parent asked for it is then treated as "delivered" and derived by every other parent, which asks its own sibling input for it, and so on.
4. **Result with both patches:** 80,812 -> 2,687 rels (30x), best plan cost unchanged. CPU 17.0 s -> 5.0 s, against 4.4 s with the merge join rule removed (all include JVM start).
5. **Main weakness: reach.** It needs `calcite.planner.topdown.opt=true` AND `calcite.enable.join.commute=true`, both off by default. In the default configuration the same 4-table query makes only 749 rels.
6. **Neither patch is plan-neutral on ties.** Each changed one plan under the top-down flag. Both are ties in the planner's row-only cost comparison.

## 1. Status today

- Repository: apache/calcite. Issue: https://issues.apache.org/jira/browse/CALCITE-7903
- VERIFIED (Jira REST, last re-read about 00:41 UTC Dec 25): Open, Major, **unassigned, 0 comments**, no fix version, affects 1.42.0, updated 2026-10-29. Development panel shows 0 PRs, 0 commits. One link: "relates to CALCITE-7902". The changelog holds only that link.
- Willingness: the reporter, Andrey Minogin, wrote "I'd like to work on this" on CALCITE-7902 only. On dev@ (2026-10-29): "I'd like to submit a fix for CALCITE-7902 myself, unless someone is already on it". He made no such offer for 7903. INFERRED: he is still the natural person to ask first.
- PR searches (GitHub pages through the summarizing fetcher, Dec 24):
  - `7903`: 0 results.
  - `TopDownRuleDriver`: 11 PRs, none for this issue.
  - `merge join collation planner created:>2026-06-01`: 0 results.
  - open PRs for `enforcer OR EnumerableSort OR EnumerableMergeJoin`: 0 results.
  - `author:minogin`: only #5372 (CALCITE-7902, merged Dec 17).
- Commits to the relevant files since the 1.42.0 release (local git log, history back to 2026-07-16): 77ec160f (CALCITE-4542), 771615e8 (CALCITE-7902), 4973f548 (CALCITE-7965), 9acb3745, 0ee723e8, 6484bed4, nullness migration, 587769bc. Only 77ec160f changes this issue's behaviour measurably.
- Related open work, none of it competing directly:
  - #3414 / CALCITE-5991 (fewer AbstractConverter tasks, open since 2023, assigned to asdfgh19).
  - #2630 / CALCITE-4920 (logical space pruning, open since 2021, assigned to Jinpeng Wu).
  - #2487 (superseded by #5344).
- **Availability: available.** Ask on the Jira before coding.

### The dev@ thread
VERIFIED, https://lists.apache.org/thread/d44svks4p8orqvkm9lgb9vcl1pl4gsck. Julian Hyde, 2026-10-28:

> If you could create a test case (either a junit method or an .iq file with a single query) and log a performance bug, I think it would be useful. Someone could point an agent at it and ask the agent to "make this query plan faster without breaking any other queries".

This is an invitation to log the bug, and it is openly tolerant of agent help. It is not an agreed design. No maintainer has answered the reporter's question: "Is this growth expected for 4 tables, or is something enumerating more collations than it needs to?"

## 2. Policy

**Class: none_found for a Calcite-specific AI rule. ASF guidance applies, and the social bar is high.** No exclusion.

- VERIFIED: a search of site/develop, howto.md, README and .github for AI terms found nothing. AGENTS.md covers only a project description and security.
- VERIFIED, https://www.apache.org/legal/generative-tooling.html: "When providing contributions authored using generative AI tooling, a recommended practice is for contributors to indicate the tooling used to create the contribution. This should be included as a token in the source control commit message, for example including the phrase 'Generated-by: ...' or 'Co-authored-by: ...'". The contributor must also be entitled to license the output and be confident it contains no incompatible third-party material.
- VERIFIED: Calcite has not settled the trailer wording. CALCITE-7752 (proposing `Assisted-by:`) is open. Julian Hyde: "This is a policy decision, so needs to be made by the PMC". Alessandro Solimando prefers no mention in the commit but thinks "it's very important to have it in the PR description" (https://lists.apache.org/thread/m32gd16x0oc78g4l9gr61x6hyy08og30).
- VERIFIED in git log since July 16: more than 30 commits on main carry an AI trailer, including the CALCITE-7902 fix.
- **Decisive social precedent (September 2026), "Frank Chen's AI slop"**, https://lists.apache.org/thread/n13jtvdqggpb9wss0nzvs8fwnxqtg5do and the follow-up "Large IN predicate performance work and Calcite PRs". A contributor filed several planner/parser performance Jiras and PRs quickly. Julian Hyde put "-1 slop" on them and asked whether to ban him:
  - "Submitting a change to an open source project is a conversation between the contributor and the committer."
  - "a good (human) engineer can make their case in one paragraph, and you submitted that one paragraph plus a few dozen more. Less is more."
  - He objected to evidence taken from one query: "I need to ascertain whether a change is good for Calcite as a whole."
  - Zhen Chen: "The normal workflow is to first create a Jira ticket for discussion, then write the code".
  - Mihai Budiu on 1-3% gains: "if you make measurements you have to show some variance bars."

**Claiming** (VERIFIED, site/develop/index.md): "If you are going to take on the issue right away assign it to yourself. To assign issues to yourself you have to be registered in JIRA as a contributor." That is requested by e-mail to jira-requests@calcite.apache.org with the site's template. An ASF Jira account is requested through https://selfserve.apache.org/jira-account.html. Also: "Please avoid tagging specific people in the JIRA case asking for feedback." Then mark the issue "in progress", and "pull-request-available" when done.

**FIRST PUBLIC STEP (human, personally):** get the Jira account and contributor status, then post ONE short comment on CALCITE-7903, in their own words, saying:
- the time improved about 6x on main through CALCITE-4542 but the memo did not shrink;
- the two causes, with one small table;
- a question: is deriving only from orders that are really delivered acceptable, and does the reporter plan to work on this?

Wait for an answer, then self-assign. One PR at a time.

**An AI assistant may** measure, explain code, draft tests and review locally. **It may not** post, open PRs or write review replies here (our own rule), and its use must be disclosed in the PR description.

## 3. Reproduction

Scripts and exact commands: `/home/user/Oss/oss-engineering/investigations/calcite-7903/` (README.md). Commit `febe25f6ead891eb735466d10a4164e608762980` (2026-12-24, still the tip of main at 00:41 UTC), Gradle 8.14.8, OpenJDK 21.0.13. Release run: calcite-core 1.42.0 from Maven Central. Maven Central returned HTTP 429 to Gradle, so the build used Google's public mirror.

### 3.1 Four-table chain, top-down + commute (MEASURED)

| | 1.42.0, no MJ | 1.42.0, MJ | main, no MJ | main, MJ |
|---|---|---|---|---|
| RelSets | 137 | 137 | 137 | 137 |
| RelSubsets | 278 | 2,953 | 278 | 2,953 |
| RelNodes | 1,696 | 77,971 | 1,757 | 80,812 |
| Sort enforcers | 0 | 57,265 | 0 | about 59,460 |
| of these, on an already sorted input | 0 | 54,595 | 0 | 56,792 |
| distinct (set, required order) targets | 0 | 2,670 | 0 | 2,670 |
| rule firings, total | 3,427 | 65,246 | - | 32,174 |
| EnumerableLimitRule firings | 0 | 61,514 | 0 | 28,181 |
| JoinAssociateRule firings | 340 | 340 | - | 338 |
| best cost (rows) | 1.21684e11 | 1.21681e11 | 1.21684e11 | 1.21681e11 |
| process CPU, s | - | 111, 104 | 4.4 | 18.0, 17.1, 17.0 |
| planning wall, s (noisy) | 7.1 | 152-179 | 4.4-11.8 | 16-27 |

The largest set has 34 subsets on 1.42.0 and main: permutations and prefixes of up to 3 key columns.

### 3.2 What made main faster (MEASURED, main with a single change reverted)

| Variant | RelNodes | LimitRule firings | CPU s |
|---|---|---|---|
| main | 80,812 | 28,181 | 17-18 |
| main without the CALCITE-7902 clause in VolcanoRuleCall | 80,812 | 28,181 | 18.5 |
| main with TopDownRuleDriver/Queue from before CALCITE-4542 | 77,971 | 61,514 | 100.5 |

JFR on 1.42.0: 64% of samples are inside `OptimizeGroup.perform`, that is, repeated scans of big sets. INFERRED: ApplyRules now applies matches lazily, so far fewer finished groups are optimized again after set merges.
JFR on main (771 samples): registration about 54%, `fireRules` 28%, `propagateCostImprovements` 19%, `getOptimizeInputTask` 61% inclusive. The work is spread out and proportional to memo size, so reducing the memo is the right lever.

### 3.3 Prototypes on main, 4-table chain (MEASURED)

| Variant | RelSubsets | RelNodes | Sort enforcers | CPU s | best cost |
|---|---|---|---|---|---|
| main | 2,953 | 80,812 | 59,463 | 17.0 | 1.2168091180977426e11 |
| A: sort the unordered subset + limit-rule predicate | 2,946 | 23,714 | 2,664 | 9.2 | identical |
| B: derive only from natively delivered orders | 494 | 3,374 | 904 | 5.1 | identical |
| A + B | 494 | 2,687 | 217 | 5.0 | identical |
| no merge join rule | 278 | 1,757 | 1 | 4.4 | 0.0024% higher |

(The enforcer column counts one AbstractConverter in every row.) The same change A on 1.42.0 gave 77,971 -> 23,508 rels, identical cost, 162 s -> 35 s wall in one run each.

Growth:

| Query | main | A | A + B | no MJ |
|---|---|---|---|---|
| 3 tables, commute | 1,925 | 1,096 | 370 | 247 |
| 4 tables, commute | 80,812 | 23,714 | 2,687 | 1,757 |
| 5 tables, commute | not run | not run | 26,454 (13.4 s CPU) | 16,387 (11.1 s CPU) |
| 5 tables, no commute | 8,221 | 5,505 | 1,841 | not run |
| 4-way star, commute | 36,664 | 10,156 | 1,134 | not run |

Two hypotheses that turned out weak:
- `EnumerableLimitRule` matching pure sorts (p3): removes 28,181 firings but no rels. On 3 tables the rel count was unchanged.
- `deriveTraits` requesting a child order longer than the join keys (p5): 1,925 -> 1,913 rels on 3 tables.

### 3.4 Plan quality (MEASURED)

- `QueryMatrix.java`: 12 queries (pre-sorted inputs, swapped 2-key joins, outer, aggregate, limit, union, star) x commute on/off x {main, A, A+B}: **rows and cpu cost printed identically in all 24 cases.**
- Targeted core tests with A, and with A + B (`*TopDown*`, `plan.volcano.*`, `*Enumerable*`), default settings: 420 run, 0 failed, 6 skipped.
- JdbcTest + CoreQuidemTest + TpcdsTest + PlannerTest with top-down switched on in saffron.properties (613 tests):

| Variant | Failures | Difference from unpatched main |
|---|---|---|
| unpatched main | 27 | - (these exist today) |
| A | 28 | `PlannerTest.testThreeWayJoinWithJoinAssociate` |
| B | 27 | one plan in `sub-query.iq` |
| A + B | 27 | the same plan in `sub-query.iq` |

- Case A: picks `Sort [ID, FK]` where `Sort [ID]` is enough. `[ID, FK]` satisfies `[ID]`. INFERRED to be a row-cost tie.
- Case B: the sort sits above a left hash join instead of below it. In my harness version, rows cost is exactly equal (482.96280) and cpu is 1690.7 vs 1701.9.
- VERIFIED: `VolcanoCost.isLe/isLt` compare rows only (VolcanoCost.java:100-118), so such ties are broken by discovery order.
- For JdbcTest several failure messages are an empty `AssertionError`, so "same" there means same test, not same plan. The full core suite was NOT run. CI runs top-down off, so CI would not have caught either change.

## 4. Root cause (paths under core/src/main/java/org/apache/calcite, at febe25f6)

**Cause A: enforcers for every ordered pair.** Confidence high.
1. `plan/volcano/RelSet.java:193-258`, `addConverters`: when a subset becomes required (or delivered) it is paired with every delivered (or required) subset, and line 252 calls `convention.enforce(from, to)`.
2. `adapter/enumerable/EnumerableConvention.java:56-72`: `enforce` puts an `EnumerableSort` on `from` as it is.
3. With k delivered and m required orders in a set, that is about k*m sorts. Up to 34 orders per set occur here.
4. `EnumerableSort.implement` performs a full `orderBy`, and `Sort.computeSelfCost` ignores the input's order. The `[]` subset contains every rel of the ordered subset, so its best cost is never higher. A sort from an ordered subset can therefore never win.
- Falsifier: a query where A yields a higher row cost. None found.

**Cause B: requested orders become "delivered" and are derived again.** Confidence high for the mechanism, medium that no useful plan depends on it.
1. `EnumerableMergeJoinRule.java:93` requires one fixed ascending order per join.
2. `TopDownRuleDriver.convert` (611-616) passes a required order through Project, Filter and joins. The copies are registered, so the subset is marked delivered.
3. `DeriveTrait.derive` (904-907) then loops over every delivered subset, whatever the origin of its order.
4. `EnumerableMergeJoin.deriveTraits` (312) accepts any permutation of the join keys, with `DeriveMode.BOTH` (354), and requires the matching order from the other input. That request is passed through again, and so on.
- Evidence: skipping subsets whose only non-enforcer rels came from `passThrough` cuts subsets from 2,953 to 494, with the same best cost.
- Falsifier: a query where B yields a higher row cost.

## 5. Design options

| Option | Change | Benefit | Risk |
|---|---|---|---|
| **A minimal** | `EnumerableConvention.enforce` sorts the unordered subset. Optional: `EnumerableLimitRule` matches only sorts with OFFSET/FETCH | 3.4x fewer rels, about 1.8x less CPU. Enumerable only, about 5 lines | Does not cure the growth in subsets. Tie-breaks move |
| **B broader** | `TopDownRuleDriver` derives only from orders delivered natively | 24x fewer rels alone, 30x with A. INFERRED to help every top-down convention | Changes search behaviour for third-party planners. A plan reachable only by deriving a requested order would be lost |
| **C architectural** | Order requests as "any permutation of these keys", or pruning (CALCITE-4920) | Best asymptotics | Months, API design, stalled since 2021 |

Workloads that could regress: B with conventions whose joins rely on deriving a requested distribution or order. A with a subclass that relied on `enforce` keeping the ordered input, for example a partial sort. Enumerable has no partial sort today.

**Recommendation.** Present A and B together in the Jira comment and let maintainers choose. Submit them as two changes, because they have different owners and risk.
- If they accept B, do B first: it fixes the cause. TopDownDeriveTest from CALCITE-4542 is the natural home for its tests.
- If they are wary of the driver, submit A alone and say plainly that it is a partial fix.
- Do not submit the prototype patches. They are evidence only, and the human must write and defend the final code.
- Do not bundle p3 or p5.

## 6. Benchmark strategy

- Regression test first: a junit test that plans the chain and asserts a memo bound. The planner's `allSets` is package-private, so it belongs in `org.apache.calcite.plan.volcano`. This is what Vladimir Sitnikov asked for in the September thread ("we need a test in Calcite").
- JMH in `ubenchmark`: none of the 14 existing class names covers Volcano join enumeration (I did not read every file). Add chain and star queries of 3-5 tables, merge join on/off, commute on/off.
- Report rels, subsets, firings, allocated bytes and time with variance. Follow #5448: interleaved fresh JVMs, exact allocations, plan and cost parity checks.
- Cover more than one query shape, or the "one narrow benchmark" objection returns.
- Show plan parity with top-down ON (27 known failures as the baseline). Ask whether Konstantin Orlov's TPC-H/TPC-DS planner tests could be run; he did that for #5344.

## 7. Correctness risks

Invariants:
- The best cost of every required subset must not rise.
- An enforcer's input must stay in the same RelSet, and its traits must satisfy the target.
- Natively sorted inputs must still be derived (matrix queries `sorted*`, `mix*`).
- Set merges must carry over the information "came from passThrough".
- Merge join inputs must agree on key order and direction.

Existing tests: TopDownOptTest, TopDownDeriveTest, CollationConversionTest, TraitPropagationTest, EnumerableJoinTest.
Needed: memo-bound test; swapped-key derive; descending and NULLS FIRST; derive after a set merge; a custom convention with distribution traits; a cost-parity matrix.

Side finding (MEASURED, separate bug): with top-down on, unpatched main throws `AssertionError` in `EnumerableMergeJoin.<init>` (line 94) through `passThrough` in `interpreter.iq` and `sub-query.iq`. I did not check whether it is already filed. Do not mix it into this work.

## 8. People and process

- No CODEOWNERS file. Mihai Budiu commits most changes, but said on #5344 that he doesn't know the planner architecture well and sent it to Konstantin Orlov, who gave the substantive review.
- Sample of 6 recent performance or planner PRs by non-maintainers of this area (GitHub pages through the fetcher; authors' committer status not checked):

| PR | Opened | First human response | Outcome |
|---|---|---|---|
| #5262 avoid map lookups | Sep 13 | same day | merged Sep 15 |
| #5263 quadratic validation | Sep 14 | same day | merged Sep 16 |
| #5448 getInputCount | Nov 24 | same day | merged Nov 29 |
| #5449 trait lookups | Nov 24 | same day | closed same day: "I don't think these improvements justify the PR" |
| #5372 CALCITE-7902 | Oct 29 | 15 days | merged Dec 17 (marked stale in between) |
| #5344 CALCITE-4542 | Oct 19 | same day (question); substantive review after 50 days | merged Dec 11 |

- INFERRED: a small local change gets a same-day answer. A driver change (option B) waits weeks for one expert.
- PR essentials (VERIFIED, .github/pull_request_template.md): Jira title, PR title and commit message must match exactly, `[CALCITE-XXXX] ...`; Jira a day or so before the PR; SQL reproducer; `./gradlew build` passes. Avoid force-push during review; squash when asked. The Jira title may need rephrasing towards desired behaviour.
- CLA: the ASF ICLA is referred to by the generative-tooling page. I found no per-PR CLA or DCO gate in the files read.

## 9. Effort, hardware, GSoC

- 8-12 human days: 3-4 to learn the Cascades-style driver, 2 for Jira discussion and diagnosis, 2-3 for code and tests, 2-3 for benchmarks and review. A alone: 3-4 days. Calendar time 3-8 weeks because of review.
- Hardware: any laptop. No data, no cluster, no GPU. About 3 GB heap.
- GSoC: VERIFIED weak. A Jira search for gsoc/mentor labels in CALCITE returned 0 issues, a dev@ search found only 2016 and 2018 threads, and our G-org-history report found no Calcite ticket or project for 2024-2026. The ASF umbrella exists, but a Calcite mentor would have to be found.

## 10. Why it might be rejected

1. Two non-default flags are needed. A maintainer may say "don't enable commute; use a join-ordering program", or remove the rule.
2. Most of the user-visible pain already went away with CALCITE-4542.
3. B changes a shared search strategy, and only one or two people can review it.
4. Plans change on ties. Somebody's golden files will move.
5. The evidence so far is synthetic: chain and star joins with declared row counts, no TPC-DS memo numbers.
6. After the September incident, a long AI-assisted write-up from an unknown contributor will be received badly. One paragraph and one table.
7. No release manager for 1.43 was reported in the first wave, so a release may be slow (not re-checked).

## 11. Field summary

| Field | Value |
|---|---|
| Problem | Memo grows 46x when EnumerableMergeJoinRule is present; same logical search, same final cost within 0.0025% (MEASURED) |
| User impact | Top-down users with commute and Enumerable merge join; B probably also other top-down conventions (INFERRED). Default users: none |
| Source files | RelSet, TopDownRuleDriver, EnumerableConvention, EnumerableMergeJoin, EnumerableMergeJoinRule, EnumerableLimitRule |
| Root cause | A and B above (MEASURED by prototype) |
| Possible implementation | B in the driver plus A in EnumerableConvention, as two changes |
| Competing work | None found (VERIFIED) |
| Confidence | High on diagnosis, medium on acceptance |

### Proposed score

| Criterion | Score | Reason |
|---|---|---|
| Production user impact /18 | 5 | two non-default flags |
| Measured benefit /15 | 12 | 30x smaller memo, about 3.4x less CPU; timings noisy |
| Technical depth /12 | 11 | Cascades search, trait propagation |
| Demand and alignment /12 | 6 | a founder asked for the bug to be logged; no design agreed |
| Reproducibility /10 | 10 | exact, deterministic |
| Feasibility /10 | 9 | prototypes work |
| Ownership potential /8 | 6 | few people know this driver; CALCITE-5991 and 4920 are nearby |
| GSoC /7 | 1 | no verified route |
| Portfolio /5 | 5 | clear before/after story |
| Reviewability /3 | 2 | small diffs, subtle behaviour |
| **Subtotal /100** | **67** | |
| Penalty: unclear maintainer interest | -3 | nobody has answered the issue |
| Penalty: compatibility risk | -3 | plan changes on ties; shared driver |
| **Total** | **61** | |

### Not verified
- Behaviour on Ignite, Dremio or other third-party conventions.
- Full core test suite, and top-down runs of modules other than core.
- 5-table commute on unpatched main (not run because of its expected size).
- TPC-DS memo sizes before and after.
- Non-top-down mode with commute on 4 tables. The reporter says it "takes very long". Neither prototype targets that mode.
