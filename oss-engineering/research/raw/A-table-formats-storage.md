# Table formats, storage and serialization: repo screen and opportunities

Research date: 2026-12-24 (UTC). Read-only: nothing posted, opened, starred or pushed.

Labels: **VERIFIED** = fetched this session. **INFERRED** = my reasoning. **UNVERIFIED** = secondary or unconfirmed.
GitHub pages were read through WebFetch, which returns a model-written digest of the page. Comments and "Development" links do not always render, so "no comments" and "no PR" mean "none shown", not "none exist". Quotes from policy files come from raw.githubusercontent.com. Quotes from issues and PRs come through that digest. Recheck any issue before acting on it.

**No upstream project was built, tested or benchmarked.** The only thing executed was a small standalone standard-library model (section 4).

## 1. Bottom line

- Best sustained target: **delta-io/delta-kernel-rs** (not on the assigned list; found as an adjacent repo). It has collaborator-filed, scoped memory/CPU issues, dhat and criterion infrastructure, and quick reviews in a small sample.
- Best visibility and ASF GSoC umbrella: **apache/iceberg-rust**. It is crowded: 188 open PRs, and hot issues often get a PR within a day.
- Four opportunities qualify. Four more are on a watchlist because of a claim, an overlap or missing design consensus.
- Main caveat: kernel maintainers have rejected allocation micro-optimizations before. Measured end-to-end benefit and a small diff are needed.

## 2. Repository screen

Release pages often showed only month and day; the year 2026 is INFERRED there. "Build" is INFERRED for every repo.

| Repo | Status / latest release | AI policy class | Build here | Perf (1-5) | Recommendation |
|---|---|---|---|---|---|
| delta-io/delta-kernel-rs | active, v0.32.0 (2026-12-16) | restricts_autonomous | easy | 5 | deep_dive |
| apache/iceberg-rust | active, v0.11.0 (Nov 3) | restricts_autonomous + disclosure | moderate | 5 | deep_dive |
| apache/parquet-java | active, 1.18.2 (Nov 11 2026), 1.19.0-rc11 (Dec 23 2026) | none_found | moderate | 4 | maybe |
| delta-io/delta-rs | active, rust-v1.1.5 (Nov 27), python-v1.7.0 (Nov 22) | restricts_autonomous | moderate | 4 | maybe |
| apache/iceberg | active, 1.12.0 (Sep 30) | restricts_autonomous | moderate | 3 | maybe |
| apache/iceberg-python | active, 0.12.0 (Sep 1) | restricts_autonomous | easy | 3 | maybe |
| apache/iceberg-go | active, release not checked | none_found | easy | 3 | maybe |
| delta-io/delta | active, 4.5.0 (Dec 12) | none_found | hard (Spark) | 2 | skip |
| apache/opendal | active, v0.60.0 (Dec 8) | disclosure_required | moderate | 2 | skip |
| apache/parquet-format | active, commits Dec 14 2026 | none_found | easy (spec) | 1 | skip |

### 2.1 AI policy and contribution rules (VERIFIED from default branches)

**apache/iceberg**
- https://raw.githubusercontent.com/apache/iceberg/main/AGENTS.md : "**Never open a PR generated from an issue without a human in the loop.**"; "**Never auto-generate replies to review comments.**"; "For commits authored using generative AI tooling, include a `Generated-by: <tool>` token in the commit message."
- site/docs/contribute.md, "Guidelines for AI-assisted Contributions": "The PR author should **understand the core ideas** behind the implementation **end-to-end**, and be able to justify the design and code during review."
- PR description: one paragraph under 120 words. JMH results expected for perf. Large changes: improvement proposal, dev list, 3 PMC votes. No CLA/DCO requirement seen for PRs.

**apache/iceberg-rust**
- https://raw.githubusercontent.com/apache/iceberg-rust/main/AGENTS.md : "In AI Disclosure, name the areas of uncertainty or assumptions a reviewer should focus on." The PR template has an "AI Disclosure" section linking the Iceberg guidelines.
- CONTRIBUTING: limit on open non-draft PRs for people without write access; discourages PRs over 300-500 lines; conventional-commit titles; `public-api.txt` check; discuss larger work first.

**apache/iceberg-python**
- https://raw.githubusercontent.com/apache/iceberg-python/main/AGENTS.md : "**Never** modify GitHub state without explicit user approval for that specific action…"; "**Ask first** before any GitHub write"; "Ensure that there are no existing PRs for this feature before beginning development."

**delta-io/delta-kernel-rs**
- https://raw.githubusercontent.com/delta-io/delta-kernel-rs/main/AI_POLICY.md : "If you use AI tools to assist with code generation, you must fully understand every line of the resulting contribution."; "PRs that appear to be raw AI output submitted without meaningful engagement from the author may be closed without review."; "Automated bots or agents that post AI-generated content without human review are strictly prohibited".
- CONTRIBUTING: issue/design sketch, then POC, then small PRs; two code-owner approvals; conventional commits; "PRs from contributors who do not review others' work will be lower priority".
- Triage issue #3796 (scovich) lists stale issues and says "DO NOT use LLM agents to take automated action based on this list." https://github.com/delta-io/delta-kernel-rs/issues/3796

**delta-io/delta-rs**
- https://raw.githubusercontent.com/delta-io/delta-rs/main/CONTRIBUTING.md : "PRs that appear to be fully generated by AI with little to no engagement from the author may be closed without further review."; "Only submit a PR if you are able to debug and own the changes yourself"; "Be upfront about AI usage and summarise what was AI-generated".
- `take` comment self-assigns; DCO; open as draft; bug fixes start with a failing-test commit.

**apache/opendal**
- https://raw.githubusercontent.com/apache/opendal/main/CONTRIBUTING.md : "Pull requests must disclose material AI involvement in the AI Usage Statement below"; "OpenDAL does not accept speculative fixes for unverified bugs or mechanical refactors without an agreed technical goal."
- AGENTS.md: no AI co-author trailers; service changes must be reproduced against the real service.

**None found** (searched CONTRIBUTING / AGENTS / PR template)
- delta-io/delta: DCO; an agreed issue is needed for major features (over about 100 changed lines, or user-facing).
- apache/parquet-java: AGENTS.md only points to test guides; no CONTRIBUTING.md on master; "GH-ID: summary" titles.
- apache/parquet-format: spec changes go through the dev list and need implementations.
- apache/iceberg-go: "claim the issue and wait for a maintainer to acknowledge it before writing code"; one issue at a time for newcomers; 5 open non-draft PRs; DCO.
- ASF-wide guidance covers the Apache repos: "a recommended practice is for contributors to indicate the tooling used to create the contribution…" https://www.apache.org/legal/generative-tooling.html

### 2.2 Community signals (VERIFIED, small samples)

- **iceberg-rust**: one listing page of merged "perf" PRs (25 of 56) had many authors with only a Contributor badge. #3454 (JeonDaehong): opened Oct 14, first review Oct 15, merged Oct 23. #3670 (manifest parsing on the CPU runtime): two approvals, merged Nov 19. **188 open PRs** on Dec 24. #3901 was closed as a duplicate with mbutrovich noting "Review cycles are hard to come by as it is".
- **delta-kernel-rs** (3 PRs opened in detail): #3366 opened Sep 20, reviewed Sep 22, merged Sep 23; #3493 merged Oct 12; #4578 opened Dec 17, merged Dec 23 (author appears Databricks-affiliated). Most listed authors are Collaborators.
- **parquet-java**: review-starved. From perf epic #3530, #3565, #3569 and #3571 merged; #3566 and #3568 were auto-closed stale with "No reviews"; #3570 closed stale; #3567 open and stale.
- **iceberg-python**: 20 most recently updated merged PRs: 15 by Contributor-badge authors, 5 by ebyhr (Member). Welcoming, though mostly not perf work.
- **iceberg (Java)**: 15 merged PRs from a perf-ish search: mostly regular contributors, plus 4 dependabot bumps. Badge does not show affiliation.
- **delta-rs**: one listing page (25 of 402). fvaleye and ion-elgreco merge many; #5242 (yezhengli-Mr9) merged Dec 21.
- **opendal**: largely dependabot, Xuanwo and chitralverma, with several external merges on Dec 24.
- Review timing was not sampled for iceberg Java, delta, opendal, parquet-format or iceberg-go.

What gets rejected:
- kernel #2192 (avoid path allocation in dedup), closed Apr 1 2026. scovich: "don't optimize, just don't pessimize". kernel #2698 (foldhash): "Doesn't really help."
- iceberg-rust #2558 (reader bench harness): blackmwk, "I don't think it's a good time to add this benchmark harness for ArrowReader now". iceberg-rust #2100 (metadata cache) was closed by its author without a measured gain at about one task per file.

### 2.3 GSoC

- https://cwiki.apache.org/confluence/display/COMDEV/GSoC+2026+Ideas+list : VERIFIED one Iceberg idea, "Making Spark readers asynchronous when opening files". No Parquet or OpenDAL idea in the part read (characters 0-200k of 267k). The remaining 67k were not read.
- Apache projects take part under the Apache Software Foundation. No GSoC route found for Delta Lake, delta-rs or delta-kernel-rs (one web search only).
- Nothing here establishes GSoC 2027 participation.

## 3. Opportunities (best first)

### 3.1 delta-kernel-rs #3235: duplicate FileActionKey allocations in incremental scans
https://github.com/delta-io/delta-kernel-rs/issues/3235

- **State:** open, unassigned, no comments shown, no linked PR shown. Opened Sep 2 2026 by DrakeLin (Collaborator).
- **Problem:** the issue asks for "one canonical allocation" per key.
- **Code (VERIFIED at bfa3544):** `kernel/src/incremental_scan/mod.rs`, `IncrementalDedupVisitor::visit`, calls `check_and_record_seen(key.clone())`, then inserts the same key into `live_adds` or `removes`. `FileActionKey { path: String, dv_unique_id: Option<String> }`, so the clone copies the path.
- **Constraint:** `live_adds` and `removes` are public `HashSet<FileActionKey>` fields of `IncrementalScanSummary`, and FFI visits them. Pruned adds must stay in the seen set without entering `live_adds`.
- **Competing work:** none direct. **Open PR #4577** (ivanv-db) reworks `removes` into a keyed map, and its review records keys stored twice (`removes` and `remove_stats`), kept to avoid breaking the public set. **#4102** (xyzhao-s) also touches incremental scans. Start with `live_adds`, or wait for #4577.
- **Effort (human):** 2-4 days including a new benchmark; no incremental-scan benchmark was found.
- **Risks:** the "don't pessimize" bar, two approvals, API/FFI breakage, conflict with #4577.

### 3.2 iceberg-rust #3589: CPU work done on the IO runtime
https://github.com/apache/iceberg-rust/issues/3589

- **State:** open, labelled bug, unassigned, no comments shown. Opened Oct 30 2026 by alexanderbianchi.
- **Problem:** with split runtimes, Parquet decode competes with storage requests on IO workers.
- **Code (VERIFIED at 8fde49e):** `arrow/reader/pipeline.rs` spawns `open_parquet_file` on `runtime.io()`, with the comment "Footer and page-index decode also run on the IO runtime." `arrow/caching_delete_file_loader.rs:312` spawns delete loading on `runtime.io()`. Manifest parsing already uses `cpu()` (`spec/manifest/reader.rs:84`), which is the precedent from #3670.
- **Maintainer signal:** the 2027 Q1 roadmap #3984, by mbutrovich, lists this area under performance without naming an owner. This is not an endorsement of a particular design.
- **Competing work:** the reporter's PRs #3587 and #3588 were closed by the stale bot on Dec 9 and Dec 8, not on merit. #3587 had one reviewer (JeonDaehong, three comments, no reply shown); #3588 had none. Both state "No throughput benchmark has been run."
- **What is missing:** a benchmark showing IO latency under decode load, and the answers to JeonDaehong's three comments.
- **Approach:** the reporter said in Q4 he would organize this work. **Ask him first**, and offer the benchmark or a revival of #3587. Do not open a rival PR.
- **Effort (human):** 3-5 days for a benchmark plus the delete-file half.
- **Risks:** still morally the reporter's work; per-read dispatch overhead; the File Format API RFC #3958 may reshape the reader; no gain for single-runtime users.
- This reverses my earlier reading, which treated #3589 as claimed because of the draft PRs.

### 3.3 delta-kernel-rs #3233: compact FileActionKey strings
https://github.com/delta-io/delta-kernel-rs/issues/3233

- **State:** open, unassigned, no comments or PR shown.
- **Problem:** `String` to `Box<str>` shrinks the key from 48 to 32 bytes. The issue estimates about 28 MiB saved per 1M keys.
- **Code:** `kernel/src/log_replay/mod.rs`; private fields with `&str` accessors, so the API impact should be small. Seen sets also live in `scan/log_replay.rs` and `action_reconciliation/log_replay.rs`.
- **Validation:** type-size assertion, `mem-test/tests/dhat_large_table_log.rs`, log-replay tests. The issue's serde step is obsolete because that code was removed in v0.32.0.
- **Effort (human):** 1-2 days. Can precede or accompany 3.1.
- **Risks:** small gain; `into_boxed_str` can reallocate when capacity exceeds length; precedent of closed micro-optimizations. #4235 (open, scottsand-db) adds tests for key construction.

### 3.4 delta-kernel-rs #3122: batch CDF commit JSON reads
https://github.com/delta-io/delta-kernel-rs/issues/3122

- **State:** open since Aug 13 2026, opened by dengsh12 (Collaborator), unassigned, no linked PR shown.
- **Code (VERIFIED):** `kernel/src/table_changes/log_replay.rs` lines 224 and 396 call `read_json_files(slice::from_ref(&commit_file.location), ...)` once per commit in each of two passes, so the engine cannot prefetch across files.
- **Overlap:** open #4429 and #4430 (Omar-Saleh, change feed replay and memory admission).
- **Effort (human):** 3-6 days. The window size needs agreement first.
- **Verifiable:** partially. A latency-injecting local store can show the effect; real cloud stores cannot be tested here.
- **Risks:** more memory in flight, per-commit protocol/metadata validation order, overlap with the PRs above.

### Watchlist (not counted as available)

- **kernel #3236** compact `TableChangesFileAction` (368 to 192 bytes per the issue). Unassigned, but it overlaps open PR #3774 for #3232, plus #4429/#4430. #3774 has had no human review since Nov 2 and its CI benchmark run failed. https://github.com/delta-io/delta-kernel-rs/issues/3236
- **iceberg-go #2899** commit retries rescan every manifest serially (`table/snapshot_producers.go`, `checkRemovedFiles`, L1572 and L1850). Strong reported impact (3,263 manifests; 882 commits OK, 1,483 failed). The reporter offered to implement it, and the repo requires a claim plus acknowledgement. https://github.com/apache/iceberg-go/issues/2899
- **iceberg-rust #3847** footer-cache half. The RowFilter half is PR #3868, which defers footer caching pending a public cache interface. Design first. https://github.com/apache/iceberg-rust/issues/3847
- **kernel #3545** pre-size file-action validation maps. Unassigned, small, possible warm-up. https://github.com/delta-io/delta-kernel-rs/issues/3545

## 4. Local model of 3.1 and 3.3 (not a kernel benchmark)

Standalone Rust program using `std::collections::HashSet` and a counting allocator, with 1,000,000 synthetic Parquet paths, no deletion vectors, `rustc -O`. Source: /tmp/claude-0/s/710034618274/scratchpad/fak/m.rs (temporary).

| Pattern | Live heap | Peak heap |
|---|---|---|
| One set, `String` key | 178.0 MiB | 220.4 MiB |
| One set, `Box<str>` key | 146.0 MiB | 172.4 MiB |
| Two sets, cloned `String` key (current pattern) | 356.0 MiB | 391.8 MiB |
| Two sets, cloned `Box<str>` key | 292.0 MiB | 311.8 MiB |
| Single map, key to class, `String` key | 194.0 MiB | 244.4 MiB |

- In this model, one canonical key saves about 45% of live key memory; boxing alone saves about 18%.
- The table uses strings with capacity equal to length. That the kernel's strings look the same is an assumption.
- A first run used raw `format!` output, whose spare capacity inflated `String` results (223.9 MiB for one set). It is excluded because it flatters boxing.
- Timings were single runs and noisy (boxing was faster in one run and slower in the other), so **no CPU claim is made**.
- It says nothing about the share of total scan memory. That needs dhat on the real code.

## 5. Rejected candidates

**iceberg-rust**
- #2284 (parallel manifest processing on delete): appears already done on main. `delete_data_files` in `catalog/utils.rs` uses `ManifestReader`, which parses on `cpu()`. The issue is still open; a note to maintainers may help.
- Claimed: #3900 (PR #3739), #3939 (#3957), #3935 (#3945), #4001 (#4002), #1720 (#3831), #3613 (#4039), #3614 (#3740), #3370 (#4038), #3846 (#3959). New #4046 covers merged equality-delete caching.
- mbutrovich owns #3893, #3936, #3948 and epic #3262; RFC PR #3982 is open.
- #3343 (adaptive pruning) is blocked on the Arrow upgrade; #2558 is deferred.

**iceberg-python**: #4007 and #4299 (mbutrovich), #4003 (done), #4640 (PR #4650), #3129 (partly fixed by #4032), #2512 (not reproducible). #2407 was not opened.

**parquet-java**: #3996 (PR #3997), #3952 (#3953), #4013 (#4014), #3466 (largely addressed on master; #3467 open), #3237 (probably fixed by #3559), #3226 (1-4%; PR closed stale), #3566 (tomerr90 offered to take over). Complementary work: independently benchmark and review stalled PRs #3567, #3782 and #3467.

**iceberg (Java)**: #18132 (implementation exists), #17596 (drafts), #17241 (fixed by #17296), #18242 (author has a PoC), #18554 (no measurement; author has a stake).

**iceberg-go**: #2819 (pixelpapillon volunteered Dec 22; waiting for arrow-go).

**delta / delta-rs**: delta #7459 (author willing; harder fix wanted). delta-rs #5052 (PR #5055), #5050 (in progress), #4520/#4524 (several PRs), #5120 (#5126), #4750 (no reproduction), #3867 (low priority), #2776 (#4775).

**opendal**: no concrete perf issue among 46 matches.

**delta-kernel-rs**: #3232 (PR #3774); #3462, #2832, #3234 and #1974 (code removed); #2770 (listed as resolved in #3796); #2574 (under 1% in a trial); #4448 (author has branches); #701 (path-only dedup unsafe within a commit); #2798 (marginal). jtuglu1's stack #4394-#4410 and #4694-#4697 is large parallel allocation work to watch.

## 6. Gaps and access problems

- GitHub API unavailable; WebFetch digests only. Comments and linked PRs may be missing.
- GSoC 2026 page read only to 200k of 267k characters.
- Iceberg's "Open Pull Request Limit" text, referenced by iceberg-rust and iceberg-go, was not found on the page it points to.
- kernel releases page empty and contributors graph did not load; the version comes from the changelog.
- PR #2232 read only to 100k of 566k characters, so the origin of #2284 was not confirmed.
- PR searches were mostly first-page results (25 of 52 and 25 of 58 in the last two).
- Effort and build ratings are estimates.

Clones made: /home/user/upstream/delta-io__delta-kernel-rs (bfa3544) and /home/user/upstream/apache__iceberg-rust (8fde49e), both depth 1.
