# A. Emerging high-quality OSS scout

Researched 2026-12-24 (UTC). Read-only: nothing posted, opened or claimed upstream.

Labels: **VERIFIED** = fetched this session. **INFERRED** = my reading of verified facts. **UNVERIFIED** = not checked.
GitHub HTML was read through WebFetch, which summarises pages. Quotes from issues and PRs are as WebFetch returned them; quotes from repo files are from raw files.

## 1. Bottom line

1. **Best target: zarr-developers/zarr-python.** Pure Python on NumPy, CI benchmarks (CodSpeed), outsiders' perf PRs do get merged, clear AI rules, and one unclaimed regression that I reproduced here (#4293, section 4.1).
2. **Best Rust / distributed-systems target: apache/datafusion-ballista.** Outsiders merge steadily, the maintainers write precise perf issues, and `take` self-assignment exists. It has two unclaimed issues in the new pipelined exchange (#2674, #2672).
3. **Best GSoC route in this set: apache/fluss.** Sibling report G-org-history.md records a passed 2026 project, "Native RoaringBitmap Integration for Apache Fluss", under the ASF. I did not re-verify it. Fluss is busy, and one contributor (platinumhamburg) covers most KV perf work.
4. **SlateDB is closed to newcomers' PRs.** A workflow auto-closes PRs from people not on a vouch list. Earn trust through issues first.
5. **General pattern:** in these repos a good perf issue often gets a PR within hours or days. Searches with `-linked:pr no:assignee` are the only efficient way to look. Re-check every item below right before starting.

## 2. Screen

| Repo | Status | AI policy class | Build here | Perf richness | Verdict |
|---|---|---|---|---|---|
| zarr-developers/zarr-python | active, 3.5.0 (notes merged Dec 23) | restricts_autonomous | easy | 4 | deep_dive |
| apache/datafusion-ballista | active, 56.0.0 (20 Dec) | none_found (ASF guidance applies) | moderate | 4 | deep_dive |
| apache/fluss | active, 1.0.0 (22 Sep) | disclosure_required | moderate | 4 | deep_dive |
| datafusion-contrib/datafusion-distributed | active, commit Dec 24 | none_found | moderate | 4 | maybe |
| apache/paimon-rust | active, v0.5.0 (13 Nov), 0.6.0-rc2 Go binding (22 Dec) | restricts_autonomous | moderate | 4 | maybe |
| quickwit-oss/tantivy | active, 0.27.0 (Oct 17) | none_found | easy | 5 | maybe |
| slatedb/slatedb | active, merges Dec 23 | disclosure_required, plus vouch gate | moderate | 5 | maybe (issues first) |
| apache/fory | active | restricts_autonomous + disclosure, heavy | moderate | 3 | maybe |
| fjall-rs/lsm-tree | slow; last commit on main Nov 21; "WIP: V4" open | none_found | easy | 4 | maybe |
| feldera/feldera | active | restricts_autonomous + disclosure + RFC first | hard | 3 | skip |
| lakehq/sail | active, dominated by core team | none_found | moderate | 3 | skip |
| valkey-io/valkey | active | permissive | easy | 4 | maybe |

Build ratings are INFERRED from language and layout. Only zarr was actually installed and run.
Release dates for Ballista, Fluss and paimon-rust were shown without a year on the releases pages.

### 2.1 AI policy evidence (VERIFIED, raw files)

- **zarr-python** https://raw.githubusercontent.com/zarr-developers/zarr-python/main/docs/contributing.md
  - "These tools are welcome in Zarr-Python, but the same standards apply to all contributions regardless of how they were produced"
  - "PR descriptions, issue comments, and review responses must be in your own words." / "do not paste AI-generated text as comments or review responses"
  - "If you are planning a large AI-assisted contribution ... **open an issue first**"
  - The PR template has an attestation: "I am a human, these are my changes, and I have reviewed and understood every change and can explain why each is correct."
- **ballista** AGENTS.md, CONTRIBUTING.md and the PR template contain no acceptance rule or disclosure rule for AI. AGENTS.md is "Guidance for AI coding agents". ASF guidance still applies (VERIFIED, https://www.apache.org/legal/generative-tooling.html): "code generated in whole or in part using AI can be contributed if the contributor ensures that:" (licence and provenance conditions follow), and "a recommended practice is for contributors to indicate the tooling used to create the contribution", for example a `Generated-by:` token.
- **fluss** https://raw.githubusercontent.com/apache/fluss/main/AGENTS.md
  - "**AI-assisted contributions:** Complete the template's generative AI disclosure and `Generated-by` information with the actual tool used. The contributor must understand and review the design, code, and tests; do not claim human review has occurred unless it has."
- **datafusion-distributed** CONTRIBUTING.md says "## LLM Usage Policy / See: AGENTS.md". AGENTS.md has working instructions but I found no accept/disclose rule. It does forbid autonomous reviews: "Never submit, approve, or request changes autonomously."
- **paimon-rust** https://raw.githubusercontent.com/apache/paimon-rust/main/CONTRIBUTING.md
  - "The PR author should **understand the core ideas** behind the implementation **end-to-end** and be able to justify the design and code during review." / "large pull requests that appear to lack the required understanding may not be reviewed and may eventually be closed"
- **slatedb** https://raw.githubusercontent.com/slatedb/slatedb/main/CONTRIBUTING.md
  - "We no longer welcome pull requests from the general public. You must become a SlateDB contributor to submit pull requests."
  - "SlateDB encourages AI usage for pull requests. We ask that you, a human: 1. Review all non-test code line-by-line". The template needs a table of model and effort level.
  - GOVERNANCE.md: contributors are vouched for after "Opening issues that are well-researched and clearly written" and "Demonstrating constructive AI usage and avoiding slop bombs."
- **fory** https://raw.githubusercontent.com/apache/fory/main/AI_POLICY.md
  - "For substantial AI assistance, PR descriptions MUST include a short `AI Usage Disclosure` section." Review replies, design rationale and risk analysis "MUST be human-authored". It also needs two fresh AI reviewers with clean results and screenshots or links as evidence.
- **feldera** https://raw.githubusercontent.com/feldera/feldera/main/AI_POLICY.md
  - "For any non-trivial change, file an issue using the RFC template ... Please wait for a maintainer to approve the design before opening a pull request." / "We want contributors who use Feldera"
- **valkey** https://raw.githubusercontent.com/valkey-io/valkey/unstable/CONTRIBUTING.md (I read the copy served for `master`)
  - "The Valkey project doesn't impose any limitations on the use of AI tooling as long as the contribution meets the quality bar of the project." DCO required.
- **tantivy** no AGENTS.md, CONTRIBUTING.md or PR template at the paths I tried (404); README has no AI text.
- **sail** `.github/copilot-instructions.md` describes the layout only; CONTRIBUTING.md has no AI text.
- **fjall lsm-tree** CONTRIBUTING.md (313 bytes): my keyword search found no AI text.

### 2.2 Other contribution rules

- ballista: comment exactly `take` / `untake`; assignment is optional; breaking API needs an `api-change` label and an upgrade note. No DCO seen.
- fluss: PR title `[component] Title`; "Linked issue: close #xxx". In umbrella #4980 the maintainer says items without a ticket have no owner, so open a ticket and link it. FIPs are used for larger features.
- datafusion-distributed: DCO; one committer review.
- zarr-python: changelog fragment in `changes/`, tests, 100% coverage target, Conventional Commits title.
- slatedb: CLA, RFC for substantial changes, no large PRs.

### 2.3 Community signals (small samples, not statistics)

- **zarr-python**
  - #4382 (external perf PR, PursuitOfDataScience): opened Sep 20, reviewed and merged Sep 23 by d-v-b. The author gave a paired benchmark; CodSpeed ran in CI.
  - #4172 (selmanozleyen, perf) merged Jul 29. #4705 (udayraj1238) merged Dec 14.
  - Slow side: #4719 (perf, opened Dec 9) and #4517 (perf, opened Oct 16) show no maintainer review yet or little activity.
  - **What gets rejected:** #4559 was withdrawn after d-v-b objected that behaviour would depend on "a setting in the mutable global config", and to `__iter__` itself.
- **ballista**: of the 25 most recently updated merged PRs, six authors look like outside contributors (ewoodbury, cvas22, wirybeaver, raghavyadav01, NoahKusaba, TechWizard9999). All carry only a Contributor badge. #3061 (ewoodbury, perf): opened Dec 15, approved and merged Dec 22 with a before/after table and little discussion.
- **fluss**: #3529 (binary-signal, client perf): opened Jun 25, reviewed the same day by morazow who asked "Do you have benchmarks / flamegraphs for autoPartitionStrategy caching only?", reworked, merged Jul 3.
- **paimon-rust**: #1568 (JeonDaehong): opened Nov 30, reviewed Dec 1 by JingsongLi who found a regression on fragmented inputs, merged Dec 15. Good, demanding perf review.
- **tantivy**: recent external merges are mostly small. The query excluding four core authors still returned many core-team PRs (fulmicoton-dd, guilload). Many first-time PRs are open.
- **lsm-tree**: only one external merge visible since August (#337, hcrosse, Nov 21). At least seven external PRs are open, two of them perf (#332, #342).
- **datafusion-distributed**: 25-PR page shows external merges from LuQQiu, tomwhite, netgusto, AdamGS, barbarj in the last two weeks.

### 2.4 GSoC

- **NumFOCUS 2026 ideas list** (VERIFIED: https://raw.githubusercontent.com/numfocus/gsoc/master/2026/ideas-list.md) lists 20 sub-orgs. **Zarr and xarray are not among them.** A commented-out block, which looks like the 2025 list, links `zarr-developers/gsoc/blob/main/2025/ideas-list.md`. So Zarr had a 2025 ideas page; I found no evidence of an accepted project.
- **Apache repos** (Ballista, Fluss, paimon-rust, Fory) can go through the ASF. Fluss 2026 is documented in sibling report G. A search for "GSoC" in Fluss issues returned 0 results; ASF ideas live in Jira.
- **datafusion-distributed**: donation to Apache DataFusion is under discussion (#784). andygrove gave a +1 for a new repo; the vote thread was posted to dev@ on Nov 12. Result not shown.
- SlateDB, tantivy, fjall, sail, feldera, valkey: no participation found. I ran one general web search and read the sibling report; this is not proof of absence.

## 3. Clones and probes left on disk

- /home/user/upstream/zarr-developers__zarr-python (ad1d93d), /home/user/upstream/apache__datafusion-ballista (dae068a), /home/user/upstream/fjall-rs__lsm-tree (fd142c5), depth 60.
- Probe scripts: /tmp/claude-0/s/710034618274/scratchpad/bench_v2.py and bench_sweep.py (scratch space, may be cleared).

## 4. Opportunities, best first

### 4.1 zarr-python #4293: per-chunk `asyncio.to_thread` makes small chunks 2-3x slower

https://github.com/zarr-developers/zarr-python/issues/4293 . Open, no assignee, last comment seen Oct 28.

**Problem.** The default `BatchedCodecPipeline` makes one thread round trip per chunk per codec, even when the codec work is a few microseconds. For v2 arrays with no compressor or filter this is a **regression** since 3.3.0.

**Maintainer signal.** Opened by d-v-b, the most active reviewer. maxrjones (Member) posted a runnable example and blamed #3885: v2 `compressors=None` chunk writes "about 65% slower since zarr 3.3.0".

**Duo-ee's analysis (Oct 28).** A dedicated pool does not help, since the cost is the round trip. Two options: skip the hop when there is no codec work, or keep one hop and batch many chunks. Asked which is acceptable. **No answer is visible.**

**Code (VERIFIED at ad1d93d).** `src/zarr/codecs/_v2.py` L173, L180; `zstd.py` L91, L105; `gzip.py` L74, L88; `blosc.py` L338, L356; `numcodecs/_codecs.py` L218-292; helper `_batching_helper` in `src/zarr/abc/codec.py`.

**Reproduced here (VERIFIED, quick probe).** Python 3.13.18, MemoryStore, 1M int32 in 1,000-element chunks, median of 9, two runs:

| Case | write ms | read ms |
|---|---|---|
| zarr 3.2.1, v2 uncompressed | 99 | 51 |
| zarr 3.5.0, v2 uncompressed | 228 / 303 | 149 / 202 |
| zarr 3.5.0, v2 uncompressed, codec run inline (monkeypatch) | 96 / 89 | 54 / 49 |
| zarr 3.5.0, v3 uncompressed | 92 / 91 | 38 / 37 |

Sweep, 4M int32, median of 5, main -> inline (Fused pipeline for reference):

| Case | chunk | write ms | read ms |
|---|---|---|---|
| v2 none | 4 KiB | 941 -> 374 (451) | 636 -> 219 (205) |
| v2 none | 62 KiB | 96 -> 32 (41) | 60 -> 18 (24) |
| v2 none | 3.9 MiB | 8 -> 6 (6) | 4 -> 3 (3) |
| v3 zstd | 4 KiB | 1709 -> 698 (705) | 1115 -> 456 (497) |
| v3 zstd | 62 KiB | 133 -> 102 (66) | 81 -> 51 (38) |
| v3 zstd | 250 KiB | 49 -> **64** (33) | 26 -> **29** (16) |
| v3 zstd | 1 MiB | 33 -> **60** (25) | 15 -> **24** (11) |

Reading: inline is a clear win for uncompressed v2 at every size tested. For zstd it wins at 62 KiB and loses at 250 KiB, where parallel decode matters. The machine was shared (load average 2.5 to 4.3 on 4 cores), so treat these as directional.

**Suggested series (INFERRED).**
1. Small PR: v2 codec with `filters is None and compressor is None` runs inline. Fixes the regression, no tuning constant, restores 3.2.1 behaviour.
2. Benchmark PR: `tests/benchmarks/test_e2e.py` uses 100,000-element chunks only, so it cannot see this. Add a many-small-chunks layout and a v2 case.
3. Discuss a size cutoff below which compressed chunks also run inline. #4719 already uses a private 1 MiB constant for a similar choice. d-v-b asked for such logic to be centralised outside the individual pipelines (#4532, Dec 7).

**Competing work.** Read the first 25 of 98 PRs matching "to_thread / 4293 / thread pool / inline / synchronous", 25 of 37 PRs with "perf" in the title, and both PRs by Duo-ee. None fixes this. Adjacent: #4719 (scatter copy off the loop, open), #4728 (Fused worker count, open), #4531 (thread budget design), #4517 (BytesCodec dtype checks).

**Risks.** Duo-ee may still want it: ask on the issue first. Running codecs inline blocks the shared `zarr_io` event loop, which hurts concurrent callers. Maintainers dislike new global config. If `FusedCodecPipeline` becomes the default "in the medium term", the value of later steps drops. Effort: 1-2 days for step 1, 1-2 weeks for the series.

### 4.2 ballista #2674: pipelined shuffle writer lock and head-of-line blocking

https://github.com/apache/datafusion-ballista/issues/2674 . Open since Oct 27, no assignee, no comments, no linked PR.

**Problem.** Every input task locks one `Mutex<BatchCoalescer>` per output partition, and holds it while copying rows. Sends are ordered, so one full queue (default capacity 2) stalls every other output of that input.

**Maintainer signal.** Written by andygrove (Member). He wants measurement first: "Add the pipelined writer to the shuffle benchmark, then try the three changes above against it."

**Code (VERIFIED at dae068a).** `ballista/core/src/execution_plans/pipelined/writer.rs`: `Output.coalescer: Option<Mutex<BatchCoalescer>>` (L404), `Output::write` (lock + `push_batch` + `drain`, then awaits each `send`), `drive_hashed` (awaits `output.write` per partition in turn). `benchmarks/src/bin/shuffle_bench.rs` drives only `SortShuffleWriterExec`; there is no pipelined writer there.

**Path.** PR 1 is the benchmark, which is asked for and low risk. PR 2 is whichever change wins. #2858 (skip the intermediate `take`) is related but waits for a newer arrow release.

**Competing work.** 12 PRs matching "shuffle benchmark" and the first 25 of 55 matching "pipelined": none does this, by title. Epic #2652 is closed and nobody there claims it.

**Risks.** On 4 vCPU lock contention may be too small to show. andygrove closed his own attempt to add read timings to shuffle_bench (#1634) on May 1 with no reason recorded. A null result is still useful. Effort: 2-4 days for PR 1, 1-2 weeks in total.

### 4.3 ballista #2672: pipelined exchange buffers are invisible to the memory pool

https://github.com/apache/datafusion-ballista/issues/2672 . Open since Oct 27, no assignee, no comments, no linked PR.

**Problem.** Three buffers sit outside DataFusion's `MemoryPool`: the per-output queues, each hash writer's `BatchCoalescer`, and the broadcast `ReplayBuffer`. "None of these is tracked, so an executor's memory limit does not see them."

**Code (VERIFIED).** No `MemoryReservation` or `MemoryConsumer` anywhere in `ballista/core/src/execution_plans/pipelined/`.

**Path.** Start with the broadcast `ReplayBuffer` alone: grow per batch, release on removal, fail cleanly. The issue specifies that behaviour. Then the coalescers, then the queues.

**Verifiable here:** yes. Unit tests with a small pool, plus a standalone wide or broadcast query with peak RSS.

**Risks.** Queue memory is released by the consumer, so ownership is subtle. Some jobs that succeed today would fail, which needs a maintainer's agreement. Good second or third contribution, not the first. Effort: 1-2 weeks as a series.

### 4.4 fluss #4775: reuse ZSTD compression contexts in Arrow WAL serialization

https://github.com/apache/fluss/issues/4775 . Open since Oct 21, no assignee, no linked PR.

**Problem.** `doCompress()` calls the static `Zstd.compressDirectByteBuffer(...)` once per Arrow buffer, creating and freeing a native context each time, while the bucket write lock is held. The author profiled context init at roughly 15% and 23% of CPU samples on two servers within the `putAsLeader` path. A synthetic prototype (295 string columns, 100 rows) went from 9.831 ms to 8.881 ms, about 9.7%.

**Code (VERIFIED on main).** Static call present in both `ZstdArrowCompressionCodec` and `UnshadedZstdArrowCompressionCodec` (fluss-common, `org.apache.fluss.compression`). `ArrowWriter` holds one `private final CompressionCodec`, so there is a natural owner; the codec has no `close()` today. A `fluss-jmh` module exists.

**Availability.** The author ticked "willing to submit a PR". ManasBhole asked on Oct 23 if it was free and got no visible answer; that account has 0 PRs in apache/fluss. All 20 PRs matching zstd / 4775 were read by title: none does this. #4513 (buffer leak on failure) was closed as stale on Dec 8, so that leak work may be open too; check #4511.
**Must ask on the issue before starting.**

**Risks.** Native lifecycle bugs (leak, use after close, sharing between threads). The existing comment about corruption with `compressUnsafe` must be respected. The verified gain is modest and synthetic. Effort: 3-5 days including JMH.

### 4.5 datafusion-distributed #1009: dropped, unpolled partition streams keep buffers alive

https://github.com/datafusion-contrib/datafusion-distributed/issues/1009 . Open since Dec 11, no assignee, no comments, no linked PR.

**Problem.** If a consumer drops a partition stream without polling it, `RepartitionExec` keeps buffering that partition until the stage ends. Reported as worker OOM kills on TPC-H SF1000, with an empty build side as the trigger.

**Maintainer signal.** Written by gabotechs, the lead maintainer, with a proposed two-part fix. It includes a local reproduction using a 2 MiB `GreedyMemoryPool` with disk spilling off, so no cluster is needed for the core bug.

**Code (VERIFIED).** `datafusion/distributed/src/worker/impl_execute_task.rs` L47-62 builds the streams without any drop handling. Client side: `src/protocol/grpc/worker_client.rs`.

**Competing work.** All 12 open PRs matching unpolled / dropped / 1009 / RepartitionExec were read by title: none fits. A search of apache/datafusion issues for the root cause returned 0 results.

**Risks.** The lead maintainer may fix it himself; he is very active and it is 13 days old. Polling once with a no-op waker is a workaround; a cleaner fix may belong in DataFusion's `RepartitionExec`, which could itself be a good upstream PR. The remote half is only partly testable here. Governance is in flux (#784). Effort: 4-7 days.

## 5. Checked and rejected (do not re-investigate)

**tantivy** (issues get a PR almost at once)
- #3287 seek is linear in blocks: 0xamlab wrote "I'm taking this" on Nov 25; #3290 is linked.
- #3324 SSTable key allocations: #3326 shown as linked. #3351 boxed scorers: #3352 open by the reporter.
- #3309 SSTable block encoding: written by core maintainer PSeitz with full numbers; needs a format bump; likely his own work.
- #2887 intersection window: fulmicoton's note, no scope or benchmark. #1003, #903: years old.

**ballista**
- #2675 full ExecutorMetadata per location: still open, but #2813 (merged Nov 9) shares an `Arc<ExecutorEndpoint>` and an executor table in the plan. Looks fixed (INFERRED; #2813 does not mention #2675). A polite "is this done?" would be a helpful triage act.
- #2318 in-memory shuffle: akshaychitneni asked to take it on Nov 22. #2858: waits for arrow 60/61 and #2774.
- SF1000 issues (#2662, #2024, #2025, #2290): too large for this machine.

**fluss**
- #5623 lock decomposition: superseded by the author's own #5640. #5232 batch reads outside the lock: #4768 (merged) and #4065 (closed) cover much of it, same author area. #4926: #5384 draft. #5355 sender busy spin: #5356 linked.
- #5181 distinct array aggregations: unclaimed, but its author plans a draft PR. Offering the benchmark half is possible.

**paimon-rust**
- #1605 schema cache misses: #1815 linked, "In progress". #483 benchmark harness: largely overtaken, since `benchmarks/tpcds`, `benchmarks/avro` and `benchmarks/full-text` now exist.
- #911, #1468 resource governance: real, but wide features held by an active contributor.

**zarr-python**: #4532 scatter copy (PR #4719 open); #4531 Blosc threads (design with three people active).

**arrow-go** #1766 scalar unpack allocations: given to prachisinghal-1 by zeroshade on Dec 10.

**fjall lsm-tree** #326, #327, #343 (filter and index blocks reread on every get when the cache shard is too small): excellent reports with 50-60x slowdowns, reproducible on CPU, unclaimed. Not listed because no maintainer reply is visible, #326 already contains a tested patch by its reporter, the V4 rewrite is in progress and external PRs wait a long time. Worth watching. Note that #326's effect depends on core count: with 4 vCPU there are far fewer shards, so the threshold is higher here.

**sail** #2987 unbounded shuffle memory: the reporter has fixes and promised PRs. #2731, #2563: not opened.

**valkey** #6005 cron stall: the reporter has a working branch and it needs many-core hosts. #6075 false sharing: not opened, needs many cores.

**feldera** #8410, #8342, #5547: not opened. The policy asks for contributors who use Feldera and an approved RFC.

**slatedb**: 229 open issues, many opened Dec 23 by Vanlightly from a correctness review. #2391 (`SortedRunIterator::seek` eagerly fetches skipped SSTs) is a perf-type item. PRs need vouching first.

**fory**: 13 open issues matched perf words with no PR; none is a concrete perf defect except #1776 (2024). Current work is mostly cross-language correctness.

**xarray** #10579, #9455 (sequential index loading and slow DataTree writes on high-latency stores): long-lived, design-heavy, and benefits show on remote stores. Not screened further.

**Not screened:** ibis, narwhals, fsspec, risingwave, greptimedb, paradedb, tonbo, spiceai, velox, gluten, pebble, tikv, dragonfly, cube-js, horaedb. Only policy files were fetched for some. This is a coverage gap, not a judgement.

## 6. Suggested use (INFERRED)

1. Open with zarr #4293 step 1. Comment first with Linux numbers and ask which option d-v-b prefers. Write it by hand: the policy requires your own words.
2. In parallel, build ballista's shuffle benchmark for the pipelined writer (#2674). It creates a measurement asset you then own.
3. If GSoC 2027 through the ASF is the goal, add one Fluss contribution early (#4775) to meet mentors.
4. Follow SlateDB through well-researched issues only.

## 7. Uncertainties

- WebFetch often showed a PR number beside an issue title while the Development panel said "none". I treated that number as a linked PR.
- PR searches were read by title, usually first page only. A competing PR with an unclear title could be missed.
- "No comments visible" may hide comments that did not render.
- Assignees do not always render on list pages; they were checked on each issue page in section 4.
- Reproduction covers only 4.1. The other four are read from issues and code, not run.
