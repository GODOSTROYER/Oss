# Raw research A: Apache big-data platforms (Spark, Flink, Beam, Druid, Pinot)

Date of all fetches: 2026-12-24 (UTC). Read-only research. Nothing was built, run or benchmarked in this pass.

Labels: VERIFIED = fetched this session. INFERRED = my reading of fetched material. UNVERIFIED = not checked.
GitHub pages came through the WebFetch summarizer, so quotes from issue and PR threads are the summarizer's wording unless marked "raw".
Raw sources: files from raw.githubusercontent.com, ASF JIRA REST (`curl -G https://issues.apache.org/jira/rest/api/2/search` works from this sandbox), and a shallow clone of Pinot at `/home/user/upstream/apache__pinot` (HEAD `959ad281`, 2026-12-24).

## 0. Bottom line

1. **Best sustained target: apache/pinot.** Fast human review, maintainers who write performance issues split into PR-sized parts, a `pinot-perf` JMH module, single-JVM reproduction.
2. **Second: apache/druid.** Perf PRs merge in days, `perf:` is an official PR type, JMH module present.
3. **Spark** is rich, but review of outsiders is slower and competition is heavy. **Flink** will not review a PR on an unassigned ticket. **Beam** has little CPU-verifiable work that is free, and the strictest AI rules.
4. **Attribution conflict to resolve before any commit:** Pinot forbids `Co-authored-by` trailers naming AI tools, Flink says never to add an AI agent as co-author, and Beam reserves the trailer for humans. A default "Co-Authored-By: Claude" trailer breaks all three. Use `Generated-by: <tool> <version>` where the project asks for it (Spark, Flink) and disclose in the PR text elsewhere.

| Repo | AI class | Build here | Perf richness | Recommendation |
|---|---|---|---|---|
| apache/pinot | permissive (no AI co-author trailers) | moderate (needs JDK 25) | 5 | deep_dive |
| apache/druid | none_found (ASF guidance applies) | moderate | 5 | deep_dive |
| apache/spark | disclosure_required | moderate | 5 | maybe |
| apache/flink | disclosure_required | moderate | 4 | maybe |
| apache/beam | restricts_autonomous | moderate | 2 | skip |

"Build here" is INFERRED from docs and toolchains; no build was attempted.

## 1. ASF-wide rules (all five repos)

https://www.apache.org/legal/generative-tooling.html (VERIFIED, via summarizer):
- "code generated in whole or in part using AI can be contributed if the contributor ensures that:" the tool's terms do not restrict use of the output, and third-party material is absent or used with permission.
- Recommends a commit token in the form "Generated-by: <Name of Tool> <Version>".

## 2. Repository screens

### 2.1 apache/pinot - deep_dive

- **Status (VERIFIED):** active, default branch `master`. 1.6.1 on 11 Dec, 1.6.0 on 23 Oct (https://github.com/apache/pinot/releases; page omits the year, tags confirm they are the newest). HEAD commit dated 2026-12-24.
- **Build:** Java, Maven wrapper. `pom.xml` sets `<jdk.version>25</jdk.version>` (raw). We have JDK 21, but `apt-cache policy openjdk-25-jdk-headless` shows a candidate (25.0.5.1), and Corretto 25 and the Docker image also resolve.
- **Rules (CONTRIBUTING.md, raw):** open an issue first; design doc only for major features; ask at least 2 committers for review. No CLA or DCO text matched in a grep of CONTRIBUTING.md and the PR template. `kb/skills/bench-compare.md` cites principle C6.7: "performance-sensitive changes require benchmark comparisons".
- **AI policy (raw, https://github.com/apache/pinot/blob/master/AGENTS.md):** written for coding agents, with a `kb/` of agent procedures. Decisive sentence: "Do not include `Co-authored-by` trailers that reference AI tools (e.g., Claude, Copilot)." No text found that bans or limits AI contributions.
- **Community sample (3 PRs from authors not on the core list, chosen by hand, not random):**
  - #19915 (perf, BackendArchitectX): opened Oct 17, first maintainer activity Oct 20, approved Oct 22, further benchmark requests from Jackie-Jiang, merged Nov 23.
  - #20641 (dragonknightk): opened Dec 21, reviewed and merged Dec 23 by gortiz.
  - #20366 (scottlan0113): opened and first reviewed Nov 24, merged Dec 12.
  - A listing of merged PRs since Oct 1, excluding the four most prolific authors and dependabot, shows 127 results.
- **What gets merged:** 260 merged PRs carry the `performance` label. The most recent page is mostly gortiz, yashmayya, xiangfu0, J-HowHuang. So maintainers accept perf work readily but also do much of it themselves.
- **GSoC:** no Pinot entry found under ASF JIRA labels gsoc2024, gsoc2025 or gsoc2026.

### 2.2 apache/druid - deep_dive

- **Status (VERIFIED):** active, `master`. 39.0.0 on 02 Dec, 38.0.0 on 01 Oct (https://github.com/apache/druid/releases, year not shown).
- **Build:** Java/Maven, JDK 17 or 21 (per the startup error quoted in #20739). `benchmarks/` module uses JMH. AGENTS.md gives fast single-test commands.
- **Rules (raw):** GitHub issues; "Open a \"Proposal\" issue for large changes"; short PRs; Conventional Commits titles, and `perf` is an accepted type. No CLA or DCO text matched in CONTRIBUTING.md or the PR template.
- **AI policy:** AGENTS.md exists and is purely technical. Grep for AI/LLM/generative in CONTRIBUTING.md and the PR template found nothing. Class none_found; ASF guidance applies. FrankChen021 posts automated AI reviews on PRs.
- **Community sample (3 PRs, chosen by hand):**
  - #21120 (luckyjakhar): opened Dec 10, gianm approved Dec 11, merged Dec 12.
  - #21134 (Shekharrajak, perf with JMH numbers): opened Dec 11, merged Dec 13.
  - #21127 (agali-09): closed as a duplicate of gianm's #21076. Lesson: search merged perf PRs first.
- 41 PRs match "perf" in the title since Oct 15; most of the 25 on page 1 are merged.
- **GSoC:** Druid does not use ASF JIRA (no DRUID project there), and no Druid entry was found under the GSOC project labels.

### 2.3 apache/spark - maybe

- **Status (VERIFIED):** active, `master`. 4.3.0 on 2026-10-30, 4.2.1 on 2026-10-27, 3.5.10 on 2026-11-22 (https://spark.apache.org/news/index.html). Ten commits listed on Dec 24.
- **Where issues live:** JIRA is still the record (PR titles need SPARK-xxxxx), but GitHub Issues are now enabled, with 40 open.
- **Build:** SBT or Maven; `build/sbt catalyst/testOnly` style runs should fit 15 GB RAM (INFERRED).
- **Rules (https://spark.apache.org/contributing.html):** "There is no need to be the Assignee of the JIRA to work on it"; a regression fix "must provide a benchmark to prove the problem is indeed fixed". Assignee is set at merge, so an empty assignee does not mean unclaimed. Search PRs.
- Merged PRs show as **Closed**, not Merged (raw AGENTS.md).
- **AI policy (raw PR template):** "If generative AI tooling has been used in the process of authoring this patch, please include the phrase: 'Generated-by: ' followed by the name of the tool and its version." AGENTS.md: "Always get user approval before external operations such as pushing commits, creating PRs, or posting comments."
- **Community sample (2 open perf PRs, chosen by hand):**
  - #59841 (txwyy123, first-time CI approval noted): opened Oct 27, first human review Nov 11, still open; author pinged Dec 9 and Dec 23 with no re-review visible.
  - #59159 (dwsmith1983): opened Sep 30, first visible human review Nov 3, still open.
  - Two PRs are not a review-time statistic.
- **GSoC:** SPARK-55163 "SPIP: Client-Side Metadata Caching for Spark Connect" carries gsoc2026. Whether it was accepted is UNVERIFIED.

### 2.4 apache/flink - maybe

- **Status (VERIFIED):** active, `master`. Newest tag release-2.4.0; docs menu says "Flink 2.4 (stable)". Release date not fetched. 491 open PRs.
- **Where issues live:** JIRA. GitHub Issues tab is enabled but empty.
- **Rules (https://flink.apache.org/how-to-contribute/contribute-code/):** "Only committers can assign a Jira ticket." "Pull requests belonging to unassigned Jira tickets will not be reviewed or merged by the community."
- **AI policy (raw AGENTS.md):** disclosure checkbox plus `Generated-by`; "Never add `Co-Authored-By` with an AI agent as co-author; agents are assistants, not authors"; "PRs that look AI-generated without author refinement (...) will be closed without review". Hot-path performance changes are under "Ask first".
- **Community sample (2 open perf PRs):** #30198 (YYKI) resubmits #28514, which the stale bot closed after 120 days; first review 8 days after the resubmission. #30428 (rionmonster, AI disclosed, JMH numbers) opened Dec 21, reviewed by snuyanzin Dec 24.
- **GSoC:** no Flink-owned entry found for 2024-2026; an IoTDB idea mentions a Flink connector.

### 2.5 apache/beam - skip

- **Status (VERIFIED):** active, `master`. 2.79.0 on 16 Dec, 2.78.0 on 02 Nov.
- **Rules (raw CONTRIBUTING.md):** GitHub issues; claim with `.take-issue`; reviewers assigned by `pr-bot` only after the attestation box is checked and CI passes.
- **AI policy (raw AGENTS.md and AI_POLICY.md):** "Apache Beam **does not accept contributions from fully autonomous external agents**." and "Broad goals such as \"find issues to fix\" or \"get PRs merged into Apache Beam\" do not qualify as human supervision, even if a human initiated the loop." Review replies must be human-written; external authors are capped at 3 open non-draft PRs. A multi-agent search for issues to fix is close to what that sentence describes, so I recommend not targeting Beam from this effort.
- **Perf work:** the 14 open `performance` issues are mostly 2022-2023. The current candidates are taken (section 4), and `perf-alert` issues come from Beam's own benchmark jobs, which I assume run on cloud runners (INFERRED).
- **GSoC:** strongest history of the five. ASF ideas labelled gsoc2025 (GSOC-277, 278, 279, 294) and gsoc2026 (GSOC-273, 305, 311, 315). These are idea listings; accepted projects were not checked.
- ASF itself is in the 2026 GSoC organization list (API response contained "Apache Software Foundation"). Only one gsoc2027-labelled JIRA exists so far (GSOC-336, Maven).

## 3. Opportunities, best first

### 3.1 Pinot #20465 part 2: skip null rows inside every scan filter

- URL: https://github.com/apache/pinot/issues/20465 (open, no assignee, no comments, opened Dec 4 by gortiz, label performance).
- **Problem:** with null handling on, `BaseColumnFilterOperator.excludeNulls` wraps a scan in an inner `AndDocIdSet` with the non-null rows. With AND restriction push-down off, the parent AND cannot restrict that inner AND, so the scan reads the whole segment. The issue reports 18-45 ms per query for this scan against 2-21 ms for the per-row path.
- **Confirmed in code (raw, HEAD 959ad281):**
  - Push-down default is `AndRestrictionPushdownMode.NEVER` (`CommonConstants.java`).
  - #20464 (merged Dec 18) added `NullSkippingMatcher` in `SVScanDocIdIterator` and a `skipNullsInScan` flag in `ScanBasedFilterOperator`, but only `newNullSkippingScan` in `FilterOperatorUtils` passes `true`.
  - Four other construction sites use the default `false`: `FilterOperatorUtils` lines 142, 154, 168 and `RangeIndexBasedFilterOperator` line 108.
  - Maintainer TODO above `newNullSkippingScan`: "TODO: Skip the null rows in every scan, see https://github.com/apache/pinot/issues/20465".
  - `MVScanDocIdIterator` has no null handling at all.
- **Shape of the work:** enable the existing path for single-value scans, add it to multi-value scans, then consider removing the per-row fallback.
- **Points to prove:** no slowdown for a standalone scan, since the matcher calls `_nullBitmap.contains(docId)` per row (INFERRED cost); `numEntriesScannedInFilter` changes; `getNotFalses` semantics stay right.
- **Benchmarks available:** `BenchmarkScanDocIdIterators`, `BenchmarkDictionaryExpressionFilter`, `SyntheticNullBitmapFactories` in `pinot-perf`. A plain-predicate nullable case probably needs adding.
- **Competing work:** PR searches for "20465", "ExpressionScanDocIdIterator" and null/scan keywords found only the merged #20464. gortiz's 13 PRs since Nov 25 include none for this part.
- **Main risk:** gortiz planned "each with its own PR" and is very active. Ask on the issue before coding.
- Effort: 3-5 days including benchmarks. Verifiable here: yes.

### 3.2 Druid #19505: per-hydrant overhead on realtime queries

- URL: https://github.com/apache/druid/issues/19505 (open, no assignee, opened May 22 by GWphua, label Performance).
- **Problem:** since #15757 every FireHydrant gets its own runner stack. Issue figures at 200 hydrants: 0.493 ms/op on v27, 2.930 on v37.
- **Already done:** #19518 (merged May 28) disabled thread renaming by default. Its table still shows a gap at 200 hydrants: timeseries 0.625 before #15757 vs 2.290 after the fix; scan 0.800 vs 1.365. groupBy is far faster than before (76.499 vs 2.085), so reverting #15757 is not an option.
- **Remaining proposals from the reporter:** flat merging only for query types that need it, and a thinner per-hydrant wrapper stack.
- **Confirmed in code (raw):** `SinkQuerySegmentWalker.getQueryRunnerForSegments` still builds, per hydrant, two `SinkMetricsEmittingQueryRunner`s, an optional `CachingQueryRunner`, a `CPUTimeMetricQueryRunner` and a `SpecificSegmentQueryRunner`.
- **Benchmark:** `benchmarks/src/test/java/org/apache/druid/benchmark/SinkQuerySegmentWalkerBenchmark.java` covers 4 query types and 10-200 hydrants, one row per hydrant. It needs `druid.benchmark.cacheDir` or `DRUID_BENCHMARK_CACHE_DIR` set.
- **Maintainer signal:** jtuglu1 (Contributor badge) supported systematic benchmarking; FrankChen021 (Member) merged the first fix. GWphua said they lack bandwidth for the benchmarking work, which is not the same as giving up the fix.
- **Competing work:** PR searches for "19505", "SinkQuerySegmentWalker" and "hydrant" found no open PR for this. #19545 (open) touches the same area for a different feature.
- **Risks:** the numbers are from May; re-measure on master first. One-row hydrants exaggerate fixed overhead. Metrics semantics must not change.
- Effort: 1-2 weeks. Verifiable here: yes.

### 3.3 SPARK-62350: exponential optimizer time for nested NULLIF/BETWEEN over literals

- URL: https://issues.apache.org/jira/browse/SPARK-62350 (Open, no assignee, no comments, filed and last updated Nov 25 by Yang Jie).
- **Problem (raw JIRA):** `RewriteWithExpression` substitutes any foldable definition at each reference because `CollapseProject.isCheap` is true for it, so nesting costs O(2^depth). SELECT optimizer time: 270 ms at depth 18, 1167 ms at 20, 4860 ms at 22. Over a column it stays at 30-40 ms.
- **Direction given by the reporter:** fold a `With` whose definitions are all foldable, as SPARK-60029 did for column defaults; a `With` left in a conditional branch "needs care".
- **Code:** `canSubstitute` in `sql/catalyst/.../optimizer/RewriteWithExpression.scala` (raw, still uses `isCheap`).
- **Maintainer signal:** the reporter (LuciferYang on GitHub) reviews outside PRs. In #60816 dongjoon-hyun raised the same O(2^depth) concern.
- **Competing work:** a PR search for "SPARK-62350" returns only #60816 and its backport, both closed (merged) for the other ticket. LuciferYang has open PRs in the same file (#61359, #61370), so he may take it. Ask first.
- **Risks:** correctness-sensitive rule (impure foldables such as `aes_encrypt`, errors in unselected branches); deep nesting over literals is rare outside generated SQL.
- Effort: 4-7 days. Verifiable here: yes, planning only.

### 3.4 Pinot #20465 part 4: build expression-filter bitmaps in order

- Same issue as 3.1. `ExpressionScanDocIdIterator.processProjectionBlock` calls `matchingDocIds.add(docIds[i])` once per matching row in every type branch (raw, confirmed).
- Doc ids arrive ascending, so the issue proposes collecting an `int[]` per block and calling `addN`, or using `RoaringBitmapWriter`. `SVScanDocIdIterator.applyAnd` already uses the writer.
- **Competing work:** #20407 (open, codewithsruthi) matches the search for this class and may conflict.
- **Risk:** gain is not quantified in the issue. Measure first and drop it if small.
- Effort: 1-3 days. Good first PR in the same area as 3.1. Verifiable here: yes.

### 3.5 FLINK-41656: per-record accumulator conversions in keyed batch SortAggregate

- URL: https://issues.apache.org/jira/browse/FLINK-41656 (Open, no assignee, no comments, Nov 25, reporter dylanhz).
- **Problem (raw JIRA):** for HLL `APPROX_COUNT_DISTINCT` and Welford variance aggregates, each `accumulate` converts the accumulator from internal row to Java object and back. The ticket spells out compatibility limits and the tests to write.
- **Related:** FLINK-40075 was reopened Nov 24 after dylanhz agreed the batch case is worth addressing, citing a comment by Timo on #28628.
- **Competing work:** PR search for "FLINK-41656" found nothing relevant.
- **Risks:** a committer must assign the ticket before any PR is reviewed; dylanhz may intend to do it.
- Effort: 1-2 weeks. Verifiable here: yes (codegen plus local batch job). No gain is quantified in the ticket.

## 4. Rejected or watch-only (do not re-investigate)

| Item | Why |
|---|---|
| Druid #20927 follower Coordinator CPU | Assigned to tyrobro; their JMH found only 3-5% |
| Druid #20326 large numeric IN planning | Author fixed it through Calcite and Druid PRs; no slowdown on 32+ for the original case |
| Druid #20886 compression levels | Open PR #20956 |
| Druid #20865 compaction planning | Anubhav-Roy asked for it Dec 6; large proposal |
| Druid #19937 sharded processing pool | Semantic objection from FrankChen021 unresolved |
| Druid #21282 parallel Parquet in MSQ | Proposal awaiting gianm |
| Druid #17455 filtered aggregate on double | 2024 planner gap; kgyrtkirk thinks it is a rare case |
| Pinot #19782 broker routing cost | gortiz has PRs for every part |
| Pinot #19781 non-null min/max | havefunatcode offered to take PR 1 on Dec 18; later parts depend on it |
| Pinot #20083 lazy TEXT_SCORE | Open PR #20406 |
| Pinot #20172 dedup bootstrap heap | Needs a ZooKeeper watermark design |
| Pinot #20465 part 3 (restrict inverted index child) | Real, but a runtime cost decision; better after 3.1 lands |
| Spark #60320, #60322 Python eval buffering | Open PRs #60321, #60323 by the reporter |
| SPARK-63153 History Server | Reporter has PRs for sub-tasks 1-3 and plans the rest |
| SPARK-60845 wide decimals in arrays | Follow-up by the author of open PR #59159 |
| SPARK-59974 nearest ASOF join | No PR found, but the text describes finished tests; likely has a branch |
| SPARK-61722, SPARK-61231 | Empty descriptions, filed by active Spark developers |
| FLINK-42064 ForSt metadata requests | Reporter offers a PR; needs remote storage |
| FLINK-39968 MemorySegment allocation | Open PR #30198 |
| Beam #42078 WindmillMap cache weight | Assigned, open PR #42234 |
| Beam #40607 Flink runner batch performance | PRs #40608-#40612 by the reporter |

## 5. Gaps and uncertainties

- GitHub issue and PR threads were read through a summarizer. Assignee, "Development" and comment data are as it reported them.
- Issue listings: I read the page-1 `performance` lists for Druid (25 of 39), Pinot (11) and Beam (14), all three pages of Druid issues since July, both pages of Pinot issues since August, both pages of Spark GitHub issues, and keyword JIRA searches for Spark and Flink. Druid's second Performance page was not read.
- JIRA keyword searches match summaries only and exclude tickets that carry labels in the Spark query, so some candidates may be missing.
- Community samples are 2-3 hand-picked PRs per repo and Beam was not sampled. They support "outside PRs do get reviewed", not response-time claims.
- No benchmark figure here was reproduced. All numbers belong to the cited issue or PR.
- GSoC findings are JIRA idea labels, not accepted projects.
