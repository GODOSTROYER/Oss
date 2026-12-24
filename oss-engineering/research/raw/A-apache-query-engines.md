# A. Apache query-engine ecosystem: datafusion, arrow-rs, arrow, comet, ballista, calcite

Researched 2026-12-24 (UTC). Read-only; nothing was built, run or benchmarked.

**Labels.** VERIFIED = fetched this session (URL given). INFERRED = my reasoning. UNVERIFIED = not confirmed.
**Method caveat.** GitHub pages came through a summarizing fetcher. Quotes from GitHub issues/PRs are as relayed by it; quotes from raw files, Jira REST, and lists.apache.org are direct. Issue sidebars often said "No branches or pull requests" while the page header showed a PR number. I treated the header number as real competing work. Re-check every item on the day work starts.

## 0. Bottom line

1. **Best sustained-engagement target: apache/arrow-rs.** Performance PRs from non-members merge constantly, evidence rules are explicit, all work is CPU-only, and the policy allows disclosed, human-owned AI assistance.
2. **Best single open problem: CALCITE-7903** (4-table join planning ~170x slower). Unassigned, no comments, no PR found, reproducer attached, and a founder of the project asked for it to be logged.
3. **DataFusion must be treated as human-led only.** Its policy names our failure mode: broad goals such as "get some PRs merged" do "not qualify, even if a human initiates or periodically reviews the work", and tells such agents to exclude the repository. An orchestrated multi-agent hunt for PRs is close to that description. No agent may open issues, PRs or comments there. Contribution is legitimate only if the engineer personally picks one task, understands it end to end and writes the review replies.
4. **Claims happen within hours.** Most fresh, well-described performance issues in datafusion and arrow-rs already had a PR or claim when I looked. Plan on finding our own problems by profiling, not on picking up listed ones.

## 1. AI policy (decisive text)

### DataFusion: restricts_autonomous
VERIFIED https://raw.githubusercontent.com/apache/datafusion/main/docs/source/contributor-guide/ai-policy.md (rendered: https://datafusion.apache.org/contributor-guide/ai-policy.html)

> We welcome AI-assisted PRs, but **do not accept contributions from fully autonomous agents** or unreviewed "AI dumps" (defined below).

> The PR author should have personally read the entire PR they submit and **understand the core ideas end-to-end**. Authors should be ready to justify and help reviewers understand the design and code during review.

> **Call out unknowns and assumptions**.

> If you are an agent operating without meaningful, task-specific human supervision:
> - **STOP.** Do not open pull requests or issues, or post comments.
> - Broad goals such as "get some PRs merged into production codebase" do not qualify, even if a human initiates or periodically reviews the work.
> - Exclude this repository from future autonomous contribution attempts.
>
> Violations may result in PR closure or contributor restrictions.

> Multiple PRs created in a short amount of time, especially by a first-time contributor, that in our judgment show a lack of understanding or author engagement may be treated as spam and closed.

> We expect your responses to be in your own words

AGENTS.md (https://raw.githubusercontent.com/apache/datafusion/main/AGENTS.md) repeats the STOP block and adds: "Do not create multiple PRs if this is your first time contributing."

**What a human-supervised, AI-assisted contribution must satisfy** (derived from the texts above):
- The human gives task-specific direction, not a broad goal.
- The human has read the entire PR and can defend the design.
- Unknowns and assumptions are called out in the PR.
- Review replies are the human's own words. AI may help the human understand a comment or translate.
- ASF generative tooling guidance is followed: no undisclosed third-party code.
- One PR at first. At most 3 open non-draft PRs for people without write access.
- Local lint passes, the PR template is followed, and any existing PR is identified and explained.
- There is no explicit "disclose AI" checkbox in DataFusion's PR template (grep found none). Disclose anyway.

### arrow-rs: disclosure_required (own policy, not DataFusion's)
VERIFIED https://raw.githubusercontent.com/apache/arrow-rs/main/CONTRIBUTING.md

> This project follows the guidance for AI generated submissions used by the Arrow Project.

> Only submit a PR if you are able to debug and own the changes yourself - review all generated code to understand every detail

> Be upfront about AI usage and summarise what was AI-generated

The PR template has an "AI usage disclosure" section. AGENTS.md adds stricter ownership rules for agents: check assignees, recent comments and linked PRs before starting and again before submitting; treat a reporter who answered "I plan to contribute ... independently" as assigned; stop if ownership cannot be verified.

### arrow: disclosure_required, and agents may not open PRs
VERIFIED https://raw.githubusercontent.com/apache/arrow/main/AGENTS.md

> The contributor opens the PR and writes its description in their own words. Do not open a PR or draft the description for them.

> Do not reply to review comments on the contributor's behalf, and do not draft replies for them to paste.

> Never tag or ping maintainers, and never "bump" a PR.

The PR template has a "Was AI used for this PR?" section with author and reviewer checkboxes. Policy source: https://raw.githubusercontent.com/apache/arrow/main/docs/source/developers/overview.rst ("PRs that appear to be fully generated by AI with little to no engagement from the author may be closed without further review").

### comet: restricts_autonomous (adopts DataFusion's policy explicitly)
VERIFIED https://raw.githubusercontent.com/apache/datafusion-comet/main/docs/source/contributor-guide/ai_assisted_contributions.md

> Comet follows Apache DataFusion's [AI Policy]. Read it first.

> every approval must come from a human who reviewed the change.

### ballista: none_found locally
VERIFIED: AGENTS.md, CONTRIBUTING.md and the PR template contain no AI policy text. It is a DataFusion subproject, so assume DataFusion's policy applies (INFERRED).

### calcite: none_found
VERIFIED: AGENTS.md is a short stub (project description plus a security pointer). `.github/copilot-instructions.md` returned 404. A grep of `site/develop/index.md` and `site/community/index.md` for AI/LLM/generative/copilot/claude terms found nothing. A January 2026 dev-list thread on AI contributions exists (https://mail-archive.com/dev@calcite.apache.org/msg25522.html and neighbours, seen through search results only); I found no adopted outcome. ASF guidance applies.
Climate: in the 28 Oct 2026 thread Julian Hyde wrote that with a logged test case "Someone could point an agent at it and ask the agent to 'make this query plan faster without breaking any other queries'". That is a remark, not a policy. The PMC chair's 2026 state-of-project mail says agents shift "a lot of the burden on reviewers to preserve a sane architecture".

### ASF guidance (applies to all six)
VERIFIED https://www.apache.org/legal/generative-tooling.html: AI output may be contributed if the tool's terms permit it and third-party material is absent or licensed. "a recommended practice is for contributors to indicate the tooling used", for example `Generated-by:` in the commit message.

### How the policy is enforced in practice
- arrow-rs #11366 (https://github.com/apache/arrow-rs/pull/11366): Jefffrey asked "is there a human in the loop here?" about an account with 184 PRs in 138 repositories in a week. alamb closed it on 2026-10-30, saying it was "not clear that the author is able to debug and own the changes themselves" and asking for one issue and one PR at a time. The same author's #11381 was closed for the same reason, not on technical merit.
- arrow-rs #11808 (https://github.com/apache/arrow-rs/issues/11808), "Overwhelming number of PRs": alamb labels accounts with PRs in more than 20 repositories in a month as "prolific" and ranks them lower. Rich-T-kid prioritizes regular contributors and will not read fully AI-generated PRs. Jefffrey (Dec 9) will actively close drive-by AI PRs.
- **Consequence for us:** a multi-repository spray would damage the engineer's reputation. Concentrate.

## 2. Repository screen

| Repo | Status | Latest release | Build here | Perf richness | Verdict |
|---|---|---|---|---|---|
| apache/arrow-rs | active, `main` | arrow 60.2.0, 2026-11-21 (main at 60.3.0) | easy | 5 | deep_dive |
| apache/calcite | active, `main` | 1.42.0, 2026-05-31 | easy | 3 | deep_dive (narrow) |
| apache/datafusion | active, `main` | 56.0.0, 2026-11-24 | moderate | 5 | maybe, human-led only |
| apache/datafusion-comet | active, `main` | docs mention 1.2.0; date not found | hard | 4 | maybe |
| apache/arrow | active, `main` | 27.0.0 on PyPI, 2026-12-21 | moderate | 4 | maybe |
| apache/datafusion-ballista | active, `main` | 56.0.0, 2026-11-29 | moderate | 2 | skip |

Release dates: crates.io and PyPI APIs, and Calcite's `history.md` / Q4 board report. Build ratings are INFERRED from toolchains and repository docs; nothing was compiled.

Build notes
- **arrow-rs**: plain cargo workspace; criterion benches per crate. AGENTS.md wants x86-64 and aarch64 results for shared bit utilities, and we have only x86-64. A maintainer-operated benchmark bot runs aarch64.
- **datafusion**: large workspace. A release build on 4 vCPU / 15 GB is slow (INFERRED); use `release-nonlto` and one crate at a time.
- **comet**: JVM plus native plus Spark profiles. AGENTS.md: "A full local job is hours of compute and tens of GB of disk". Many headline issues are measured at SF1000-10TB on clusters.
- **arrow C++**: cmake/ninja plus `archery benchmark diff`.
- **ballista**: standalone mode works locally; the interesting numbers are cluster-scale.
- **calcite**: gradle, JDK 21, and a `ubenchmark` JMH module. Planner work needs no data and no cluster.

Contribution rules
- datafusion / arrow-rs / comet / ballista: comment `take` to self-assign. No CLA or DCO gate seen in the files read.
- datafusion and arrow-rs: "users without write access are limited to **3 open, non-draft PRs** at a time." Fork PRs run CI on the fork.
- arrow-rs performance PRs: name the target benchmark, say which part gives the gain, cover predictable and random input, name inputs that get slower, put any new benchmark in the first commit. `unsafe` only when a benchmark shows a gain.
- arrow: issue required (`GH-NNN: [C++] ...`), large changes discussed on the mailing list.
- calcite: Jira issue normally mandatory, ideally about a day before the PR. Jira title, PR title and commit message must match exactly. Self-assignment needs contributor status in Jira, requested by e-mail.

Community signals (small samples, no statistics)
- **arrow-rs**: 296 merged PRs carry the `performance` label. Of the 25 most recently updated, 23 were badged "Contributor", 2 "Member". Three opened individually: #12740 opened Dec 16, approved by etseidl Dec 19, merged Dec 23 (AI use disclosed); #12713 opened Dec 15, approved by alamb Dec 16, merged Dec 17 (AI use disclosed); #12529 opened Dec 1, reviewed Dec 14, merged Dec 16. The open queue is large: 240 open PRs.
- **calcite**: 25 most recent merged PRs: a handful of authors (mihaibudiu most frequent), nearly all correctness. Performance example #5448 (bvolpato): opened Nov 24, reviewed by mihaibudiu the same day, who asked "did you measure the benefits of this approach?", merged Nov 29. #5344 (joooger, TopDownRuleDriver): opened Oct 19, reviewed Dec 10-11, merged Dec 11.
- **datafusion**: 254 merged `performance` PRs. The latest 25 are dominated by regulars (comphead, zhuqi-lucas, Rich-T-kid, haohuaijin, geoffreyclaude).
- **arrow**: #55444 (jules-ch, Python null bitmap): opened Nov 8, first human review Dec 10, merged Dec 16 by pitrou. Reviewers independently re-measured.
- **comet**: 25 recent merged `performance` PRs came from 8 authors, mostly regulars.
- **ballista**: 25 recent merges: 10 authors including dependabot; andygrove most frequent.

What maintainers reject (arrow-rs, datafusion)
- #12046 (viirya): unsafe short-copy dictionary expansion. Closed by its author after repeated regressions, big gains on macOS but roughly neutral on Linux.
- #10690: pre-size dictionary values. Closed by the author; etseidl: "so far not seeing much of an improvement".
- #11521, #11081, #10849, #11551: closed by the stale bot after 60 days without activity. Follow-through matters.
- datafusion #27446: alamb requested changes on Dec 22 because it "treats a symptom" and adds a new API for one case. He wants a profile showing the root cause.

### GSoC
- VERIFIED from Google's API: "Apache DataFusion" was its own organization in **2025** (185 orgs) and is **not** in the 2026 list (183 orgs). "Apache Software Foundation" is present in 2023, 2024, 2025 and 2026. Source: https://summerofcode.withgoogle.com/api/program/2025/organizations/ (and 2023, 2024, 2026).
- Which ASF projects used the umbrella in each year: not checked for arrow or calcite.
- VERIFIED 2027 dates (https://summerofcode.withgoogle.com/api/program/2027/): org applications Jan 18 - Feb 2; accepted orgs announced Feb 18; proposals Mar 15 - Mar 30; projects announced Apr 29; coding starts May 24.
- DataFusion 2027 is **undecided**. https://github.com/apache/datafusion/issues/28223 (opened Dec 10): no maintainer has confirmed mentors or an application. Member 2010YOUY01 is "neutral at this point" and expects "10x AI dump during the GSoC application period". Commenters suggested requiring a merged PR and explanations in the applicant's own words. Two applicants (mohitgurav20, lakshaydevoo-arch) are already active; mohitgurav20 floated cardinality estimation (#25610) and memory-accounting drift (#25650).

DataFusion priorities (https://github.com/apache/datafusion/issues/28297, 2027 Q1 roadmap): alamb lists remote-storage Parquet performance, joins and variant. jayzhan211 lists spilling hash join #24768, memory-limited execution #26711, blocked aggregation #24704, physical optimizer revisit #26481.

## 3. Opportunities kept (best first)

### 1. CALCITE-7903: top-down planning of a 4-table join ~170x slower with EnumerableMergeJoinRule
https://issues.apache.org/jira/browse/CALCITE-7903
- **State (VERIFIED, Jira REST):** Open, unassigned, no comments, last updated 2026-10-29.
- **Data:** same 137 RelSets and 340 JoinAssociateRule firings with and without merge join. RelNodes 1,696 -> 77,971; RelSubsets 278 -> 2,953; 61,514 EnumerableLimitRule firings; planning 0.4 s -> 70-80 s; final cost differs by 0.0025%. Needs `calcite.planner.topdown.opt=true` and `calcite.enable.join.commute=true`.
- **Reproducer:** self-contained `JoinChain.java`, calcite-core only: https://issues.apache.org/jira/secure/attachment/13086067/JoinChain.java
- **Maintainer signal:** Julian Hyde asked for the bug to be logged: "If you could create a test case ... and log a performance bug, I think it would be useful" (dev@ mail id d44svks4p8orqvkm9lgb9vcl1pl4gsck). Nobody has yet answered the reporter's question about whether the growth is expected.
- **Competing work:** GitHub search "7903 OR TopDownRuleDriver" returned 11 PRs, none for this issue. Related: #3414 (CALCITE-5991, fewer AbstractConverter tasks, open since 2023), #2630 (open since 2021). The reporter fixed sibling CALCITE-7902 and did not claim 7903.
- **Code read (VERIFIED):** `EnumerableMergeJoinRule.convert` fixes an ASC / NULLS LAST collation per join key and converts both inputs to it. `EnumerableMergeJoin.passThroughTraits` and `deriveTraits` extend, truncate and swap collations, with `DeriveMode.BOTH`. `EnumerableLimitRule` matches every `Sort` and returns at once when offset and fetch are both null.
- **Hypotheses (INFERRED, untested):** (a) derive in both directions enumerates collations nobody requested; (b) the 61,514 limit-rule firings are mostly pure sorts and enforcers, which a predicate on the rule operand would avoid. (b) is a small safe step but probably not the main cost, since the reporter says about 80% of time is outside rule firings.
- **First check:** CALCITE-7902 (committed around Dec 17) and #5344 (Dec 11) both changed planner matching/driving after 1.42.0. Re-run the reproducer on `main` before anything else.
- **Effort:** 1-2 weeks including diagnosis. Diagnosis posted to Jira is a useful result even without a fix.
- **Risks:** may be accepted as inherent; plan changes can ripple through expected plans in tests; no release manager for 1.43, so a release may be slow.

### 2. arrow-rs #11082: Base64 kernels process payloads hidden under nulls
https://github.com/apache/arrow-rs/issues/11082
- **State (VERIFIED):** open since 2026-09-14, no assignee, no comments, no linked PR. PR search "base64 created:>2026-07-15" shows only a docs PR and a dependency bump.
- **Data (reporter, arm64 macOS):** encode with 99% null retained payloads 3.888 ms -> 76 us; 50% null 4.081 -> 2.012 ms; decode 99% null 188 -> 82 us; no-null cases unchanged.
- **Code read (VERIFIED on main):** `arrow-cast/src/base64.rs`. `b64_encode` computes a length for every row and calls `encode_slice` for every row, nulls included. `b64_decode` allocates `vec![0; array.values().len()]`.
- **Extra finding (INFERRED, not filed as far as I saw):** `GenericByteArray::values()` "can include bytes that are not part of any value" (its own doc comment), so decoding a small slice of a large array allocates and zero-fills the parent's whole buffer. Decoding a large array slice by slice would then be quadratic. Needs a reproduction.
- **Ownership caveat:** the reporter wrote "I can open a PR covering encode and decode together". That is an offer, not the "I plan to contribute independently" option, and more than three months have passed. **Ask on the issue and wait for an answer before coding.**
- **Maintainer signal:** none.
- **Effort:** 2-3 days with a new criterion bench (none exists; bench goes in the first commit).
- **Risks:** narrow user base; the reporter may resume.

### 3. arrow-rs #11303 + #10694: dictionary page decode copies the whole dictionary
https://github.com/apache/arrow-rs/issues/11303 and https://github.com/apache/arrow-rs/issues/10694
- **State (VERIFIED):** both open, no assignee, no comments. #11303 opened Sep 30 by zhuqi-lucas; #10694 opened Aug 15.
- **Data:** #10694 reports about 2x parquet-cpp wall time on a 256 MiB column of distinct 256 KiB binaries (1.2167 s vs 0.6148 s, n=3), and says the cause of most of the gap is unknown. #11303 says a 100k-entry dictionary costs the same for 2 rows as for 200k.
- **Code read (VERIFIED on main):** `set_dict` in `parquet/src/arrow/array_reader/byte_array.rs` decodes the entire dictionary page into an owned `OffsetBuffer`. `extend_from_dictionary` in `parquet/src/arrow/buffer/offset_buffer.rs` then copies each referenced value again.
- **Link between the two (INFERRED):** borrowing values from the page `Bytes`, as #11303 proposes, removes one full copy of the column in #10694's file shape. It is a plausible share of the unexplained gap. No one on either issue has said this; it needs measuring.
- **Prior attempts:** #11381 implemented #11303 and was closed Oct 6 over the author's PR volume, with no technical review. #10690 (reserve) and #12046 (unsafe copy) were closed for lack of gain. Large-value benchmark already on main (#10691).
- **Ownership caveat:** zhuqi-lucas wrote "Happy to work on this" and is a regular. No PR of his since Sep 25 addresses it. **Ask first.** The #10694 investigation (profile, attribution, answer on the issue) can be done without colliding.
- **Open design question:** unreferenced invalid UTF-8 would no longer fail the read; the issue asks for that to be "worth deciding deliberately".
- **Effort:** 4-7 days.
- **Risks:** hot path, small-string regressions are what killed earlier attempts.

### 4. arrow-rs #11101: Variant memory benchmark target
https://github.com/apache/arrow-rs/issues/11101
- **State (VERIFIED):** open epic by sdf-jkl (Member), no assignee. Items: `unshred_variant` (done, #12079), `cast_to_variant` (claimed Dec 23 by itsanubhav009), `shred_variant` fully typed objects and lists (no claim seen), `variant_get` (#12573), and **memory benchmarks: peak and cumulative allocated bytes, in a separate bench target** (no claim or PR seen).
- **Competing work:** first page (25 of 56) of PR search "variant benchmark memory" showed no memory-benchmark PR. Pages 2-3 not read.
- **Why keep it:** it is benchmark infrastructure a Member asked for, low regression risk, and it builds the measurement skill needed for later memory work. Current Variant performance PRs merge quickly.
- **Effort:** 2-4 days. **Risks:** modest glory; Variant moves fast; comment before starting.

### 5. DataFusion #27101: window queries over tz-aware timestamps scale negatively
https://github.com/apache/datafusion/issues/27101 (**human-led only, see section 1**)
- **State (VERIFIED):** open, no assignee; alamb commented three times on Dec 22.
- **Data:** `max(ts) OVER (PARTITION BY .. ORDER BY ..)` on 2M rows: 500 ms at 1 partition, 1091 ms at 10; the naive-timestamp control goes 497 -> 117 ms. Suspected cause: contended refcount on the time zone `Arc<str>` from cloning ScalarValue/DataType about once per row.
- **Maintainer signal:** alamb: "fewer per-row scalars" is "the best approach"; asked for a profile.
- **Competing work:** #27446 (rgbuilds, open, changes requested Dec 22) covers LAG/LEAD only and says it does not touch running aggregates, partition-key comparison or RANGE frame search. #27410 (Sunninsky, open) is a bulk-evaluation prototype that could supersede the per-row paths. #26541 is assigned.
- **Available complement:** a profile and root-cause note on the three uncovered paths, then possibly one of them after agreeing with alamb and the two PR authors.
- **Verifiable here:** partially. The effect was shown at 10 partitions; we have 4 vCPU, so contention will be weaker.
- **Effort:** 1-2 weeks. **Risks:** overlap with #27410, policy.

### 6. DataFusion #28119 (remaining part): early emit for partial ungrouped aggregation
https://github.com/apache/datafusion/issues/28119 (**human-led only**)
- **State (VERIFIED):** open, no assignee, no comments. Reporter stuhood, Dec 7.
- **Problem:** ungrouped `AggregateStream` fails with ResourcesExhausted in Partial mode instead of emitting state and continuing as the grouped stream does.
- **Competing work:** #28219 (V3sr, open) fixes the reservation ratchet and release, and says `Partial`/`PartialReduce` early emit "remains open". #27129 merged. #27896 open for `CoalescePartitionsExec`.
- **Code read:** `datafusion/physical-plan/src/aggregates/aggregate_stream.rs`; main still has `size_post.saturating_sub(size_pre)` and `try_resize(previous_size + allocated)`.
- **Constraint:** wait for #28219 to land, then ask on the issue.
- **Maintainer signal:** none on this issue; memory-limited execution is a stated Q1 priority of jayzhan211.
- **Effort:** 4-6 days. **Risks:** V3sr is the natural owner of the follow-up; subtle empty-input semantics.

## 4. Rejected candidates (do not re-investigate without a new reason)

### arrow-rs
| Issue | Why rejected |
|---|---|
| #12820 IPC header reallocations | Reporter "glad to open a PR", 4 days old |
| #12789 view gc un-shares | Header shows #12888 |
| #12828 garbage_collect_dictionary | Header shows #12887 |
| #12778 dictionary merge heuristic | PR #12779 |
| #12707 / #12691 / #12594 nested take, interleave, concat | ranflarion contributing independently (#12708, #12692, #12595) |
| #12530 BatchCoalescer nested views | Claimed by Mola-maker; #12531 |
| #12393 stats pin buffer | PR #12418 |
| #12366 page skipping | Reporter contributing; Morgan279 also offered |
| #12305 block size ratchet | PR #12307 |
| #12250 zstd contexts | PR #12294 |
| #12072 writer metadata | PR #12073 |
| #11129 IPC LZ4 | PRs #12423 and #12317, both open |
| #9579 Snappy zero-fill | #9583 closed; #12000 (snipsnap) open |
| #10774 CachedArrayReader | zhuqi-lucas investigating; coalesce did not help; #11001 open |
| #10468 record API | alamb lukewarm; reporter moved off the API |
| #10448 DataPageV2 shrink | PR #10520 |
| #10952 benches in CI | May be declined on runner cost; another contributor offered a draft |

### datafusion
| Issue | Why rejected |
|---|---|
| #28649 array_has quadratic | Assignment requested Dec 23 |
| #28628, #28623 | PRs #28625, #28624 |
| #28593 peak_mem_used | Reporter working on it |
| #28366 CASE nullif | PR #28367 |
| #28347 join over-reserve | Claimed by lakshaydevoo-arch |
| #28257 PartialSortExec accounting | Reporter has it ready |
| #28218 cubic coercion | PR #28256 |
| #28164 ROLLUP pre-aggregation | Reporter will open a PR once the approach is agreed |
| #28151, #27914, #27869, #27851, #27575 | PRs #28152, #27920, #27871, #27855, #27576 |
| #28130 low-fanout hash join | Keshavj-13 has a prototype |
| #27591 re-probe | PR #27677 |
| #26937 distinct buffer size | PR #26941 |
| #26707, #26705 | Assigned / PR #27896 |
| #25118 array_agg merge | PR #27821 |
| #24710 IN-list lower bound | Not claimed, but a measurement question with no maintainer decision; weaker than those kept |
| #24280 null_count guard | Draft by mattp5657 shows negligible benefit |
| #23978 page-index cache | PR #27488; alamb wants an extensible API first (#28560) |
| #27310 (and siblings #27279, #27282, #27311) DataFusion vs Polars | Useful reading; Q15 comes down to CTE reuse (#8777), a large design topic |

### comet
#7074 (warrenzhu25 taking it), #7790 ("take" Dec 1), #7791 (backendArchitect active; needs large-scale numbers), #6752 (wildchaser1703, Dec 21).

### ballista
#3116 O(n^2) metrics (assigned andygrove, PR #3123). #3112-#3115 opened by andygrove on Dec 23 and shown with an avatar in the listing, probably assigned (not opened).

### arrow
#56282 cast regressions since 17 (header shows #56284), #50667 (cause is in pandas; fix proposed there), #55730 filter vectorization (author reports measured results, no PR yet), #55795 superlinear memory for 500-10,000-deep nested types (unclaimed and reproducible, but unrealistic input and no maintainer reply).

### calcite
CALCITE-3178 (PRs #5440 and #5475), CALCITE-7977 (has PR), CALCITE-7868 (unclaimed, but overlaps those PRs), CALCITE-7924 and 7869 (huangsheng working), CALCITE-7928 (exponential join ordering, has PR label), CALCITE-7985 (maintainers disagree on the approach), CALCITE-7202 (not reproducible for maintainers), CALCITE-6467 (reporter found a likely existing fix), CALCITE-2401 (stub from 2018).

## 5. Gaps and uncertainties
- Assignees shown as avatars in listings could not be distinguished from linked PRs. Anything not opened individually is marked.
- `gh`/API access was unavailable, so I could not query review states or compute latency statistics.
- Comet's latest release date was not found (Maven query returned nothing). Comet docs refer to 1.2.0 benchmarks.
- PR #10690's page was read in two parts; the reason for closure is not stated on it.
- The full CALCITE Jira performance search was not read end to end: an unresolved, unassigned text search since 2025-06-01 returned 22 issues, all listed by title, five opened in detail plus five older ones.
- No opportunity here was reproduced. All numbers are the reporters'.
