# Dossier: ballista-2674 (sibling #2672)

Labels: VERIFIED (fetched or read this session), MEASURED (run this session), INFERRED, HYPOTHESIS, UNVERIFIED.
Checked 2026-12-24 23:13 UTC to 2026-12-25 00:10 UTC.

## 0. Verdict

**Available and maintainer-requested, but the performance premise looks weak. Do not make it the flagship. It is a reasonable small benchmark-first PR (2-4 days), entered with a null result expected.**

1. The mode is opt-in and documented as experimental (VERIFIED).
2. In my model of the writer the lock is contended on about 0.5-3% of acquisitions, and a dedicated-core simulation puts the lost time at 1% or less for 8 inputs per task (MEASURED on a model, not on Ballista).
3. The proposed non-blocking send lets a stalled writer read **exactly as many input rows** as today. Queue capacity decides that, not send order (MEASURED, deterministic).
4. DataFusion's own `RepartitionExec` (56.0.0) uses the same shared `Mutex` coalescer. A PR to make it per-input (#23269) was closed by its author after a 0.5% ClickBench total change (VERIFIED).
5. Per-input coalescers add unaccounted memory. andygrove requested changes on #2518 for that reason (VERIFIED).

The two first-wave reports are both partly right: the project is healthy and welcoming (deep_dive), but this item has little measurable upside (skip as a flagship).

## 1. Status today (VERIFIED)

- Issue: https://github.com/apache/datafusion-ballista/issues/2674 , "Pipelined writer: lock-free coalescing and non-blocking fan-out sends". Opened 2026-10-27 by andygrove. Open. No assignee, label, milestone, comment, linked branch or PR. No "willingness" field. Re-checked at the end of the session: unchanged.
- Sibling: https://github.com/apache/datafusion-ballista/issues/2672 , memory accounting for the same buffers. Same date and author, no assignee, comment or PR.
- PR searches: `2674` (5 hits; only #2670 is relevant), `pipelined` (first 25 of 55 read), `shuffle_bench OR "shuffle benchmark"` (12), `coalescer OR push_batch_with_indices` (4), andygrove's latest 25, NoahKusaba's latest 25 of 58, closed `perf` PRs by others (25 of 36). None does this work. Gap: later pages were not read.
- History (`git log` over 700 commits): `pipelined/` has changed five times since #2670 added it on 2026-10-28: #2608 (client retries), #2741 (rename), #2800 (test fixtures), #2813 (executor metadata), #2718 (DataFusion 56 pin). None is a fix for this, and the code at HEAD still has the shape the issue describes. `shuffle_bench.rs` has no pipelined writer.
- Origin: comphead's review of #2670. The review itself marked the per-input suggestion as unverified and needing a benchmark; andygrove deferred it to #2674.

### Is the area moving?
- Yes for Ballista: since 2026-10-24, 28 non-bot author names appear in the commit log, led by Andy Grove (75).
- Not for this path. andygrove's December work (#3112-#3116, PRs #3108, #3123, #3127-#3130) is TPC-DS SF1000 in **staged** mode; asked on #3108 which mode the numbers were, he answered "This is staged."
- #2843 (`execution.mode=auto`, milenkovicm) would make pipelined the usual choice for non-write queries. Unimplemented; he intends to work on it. If it lands, the impact of this item rises.

### Overlapping work
- **#2858** (NoahKusaba, 2026-11-12, unassigned): replace the intermediate `take` with `push_batch_with_indices`. It names `pipelined/writer.rs`, so the third idea of #2674 lives there. It says it waits for an arrow release. **That wait is over:** Ballista's Cargo.lock has arrow 60.2.0, whose `coalesce.rs:417` has the direct-copy path (VERIFIED in the crate source).
- DataFusion **#27707** (Rich-T-kid, open): the same change in `RepartitionExec`. The visible bot runs show TPC-H SF1 unchanged and a microbenchmark that changes direction between runs.
- #2774 (NoahKusaba, open draft): sort-shuffle only.

## 2. Policy

**Ballista has no AI contribution policy of its own (VERIFIED).** AGENTS.md is guidance for AI coding agents. Its rules before a PR: run `dev/rust_lint.sh`, fill every section of the template, and use the `api-change` label plus an upgrade note for breaking API changes. CONTRIBUTING.md and the PR template do not mention AI.

**DataFusion's policy** (https://datafusion.apache.org/contributor-guide/ai-policy.html , VERIFIED live and in the repo):
> "We welcome AI-assisted PRs, but **do not accept contributions from fully autonomous agents** or unreviewed 'AI dumps'"

> "The PR author should have personally read the entire PR they submit and **understand the core ideas end-to-end**."

> "Broad goals such as 'get some PRs merged into production codebase' do not qualify, even if a human initiates or periodically reviews the work."

It also expects review replies in the author's own words.

**Does it bind Ballista?** Not stated anywhere I found. The text speaks for "DataFusion"; Ballista is a subproject under the same PMC, and its docs link to the DataFusion guide only for communication. INFERRED: follow it as if it applied. The "broad goals" sentence is directly relevant to this whole research effort: the human must choose, understand and own the task.

**ASF guidance** (https://www.apache.org/legal/generative-tooling.html , VERIFIED): recommends naming the tool in the commit message, for example `Generated-by:` or `Co-authored-by:`. Disclosure is normal here: 78 of the last 700 commits carry a Claude co-author trailer, including 22 by Andy Grove.

**Claiming** (CONTRIBUTING.md, VERIFIED): "comment `take` on it", exactly that word. "Assigning an issue to yourself is not required to open a PR."

**First public step for the human:** post a short comment in their own words on #2674, saying they plan to add the pipelined writer to `shuffle_bench` first, and asking the two questions in section 6. Then a separate comment containing only `take`. The assistant may help analyse and draft code for the human to review. It may not post, open PRs or answer reviewers.

## 3. Reproduction

Upstream SHA `dae068a06615ccc109d9a37af7bbe505a4ee1b6b` (still HEAD of main when checked). DataFusion 56.0.0, arrow 60.2.0.

**Not done:** Ballista itself was not built or run, per the build guidance. No claim below is a measurement of Ballista.

**Done:** a standalone model using the real `BatchPartitioner` and `BatchCoalescer`, with the writer's lock, drain and ordered-send logic copied. Upstream operators, Flight and compression are absent, so locking takes a larger share than it would in a real job. 16 lineitem-like columns, 8192-row batches, 13.1 M rows. Scripts and raw output: `/home/user/Oss/oss-engineering/investigations/ballista-2674/`.

**Noise:** load was 13-17 on 4 vCPU and the process got well under one core on average. Wall time and lock wait time are unusable. In particular the raw `wait_ms` values look alarming (seconds) but mostly reflect lock holders being descheduled.

### A. Head-of-line blocking (deterministic row counts)
Output 0's consumer opens its partition but does not read. 4 inputs.

| Variant | Outputs | Queue capacity | Input rows read before full stall | Rows delivered to other outputs |
|---|---|---|---|---|
| main (ordered sends) | 64 | 2 | 3,178,496 | 2,859,008 |
| concurrent sends per input batch | 64 | 2 | **3,178,496** | 2,973,696 (+4%) |
| main | 64 | 8 | 6,348,800 | 6,012,928 |
| concurrent sends | 64 | 8 | **6,348,800** | 6,053,888 (+0.7%) |
| main | 16 | 2 | 778,240 | 614,400 |
| concurrent sends | 16 | 2 | **778,240** | 622,592 (+1.3%) |

The stall point fits `(capacity + inputs) x batch_size x outputs` (3.15 M, 6.29 M and 0.79 M). Head-of-line blocking is real, but sending one batch's pieces concurrently buys at most one batch of lookahead, because an input must finish all its sends before it pulls the next batch.

This covers a full stall only. A staggered-pause run (section D of results.txt) was swamped by CPU noise and is inconclusive.

### B. Lock contention (shared coalescer, 4 inputs, 4 threads, 3 repeats)

| Outputs | Lock acquisitions | Contended, measured | Contended, simulated on dedicated cores | Producer time lost, simulated |
|---|---|---|---|---|
| 16 | 25,616 | 2.5-3.0% | 3.2% | 0.4% |
| 64 | 102,464 | 0.9-1.2% (2.3% in one section C run) | 0.7% | 0.1% |
| 200 | 320,200 | 0.45-0.6% | 0.4% | under 0.1% |

Simulated time lost at 8 inputs: 1.0% / 0.2% / 0.1%. At 16 inputs: 2.8% / 0.5% / 0.1%. The published SF1000 runs use `--vcores 8` executors.

Simulation inputs are single-input thread-CPU costs: critical section 34 / 14 / 7.6 us per piece, split 382 / 450 / 600 us per batch. About 60-70% of that CPU is inside the lock, so the issue is right that copying happens under it; there are simply many locks. The simulation leaves out futex wake-up latency, memory bandwidth, skew and slow consumers.

### C. Cost of each option (deterministic columns, plus CPU as indication)

| Variant | Peak live MiB (16 / 64 outputs) | Batches sent (16 / 64 / 200) | Bytes allocated vs main | Median Mrows per CPU-s |
|---|---|---|---|---|
| main | ~174 / ~661 | 1607 / 1632 / 1697 | - | 7.5 / 5.3 / 3.0 |
| per-input coalescers | ~340 / ~1335 | 1635 / 1784 / 1990 | -1 / -3 / -12% | 7.2 / 4.5 / 2.9 |
| indices | ~167 / ~656 | same as main | -12 / -29 / -34% | 7.0 / 5.0 / 3.4 |
| concurrent sends | ~182 / ~663 | same as main | 0 | 7.3 / 5.2 / 3.1 |

Per-input coalescers roughly **double** peak memory at 16 and 64 outputs, with no CPU gain visible. At 200 outputs all variants peak near 2 GiB because the run is too short to fill the extra buffers. The `indices` variant uses a different hash seed and plain modulo, so its CPU figures are not strictly comparable. CPU differences of this size are within the noise seen between repeats.

## 4. Root cause (at dae068a)

`ballista/core/src/execution_plans/pipelined/writer.rs`:
- `Output.coalescer: Option<Mutex<BatchCoalescer>>`, shared by all inputs of the task (L404).
- `Output::write` (L436, lock at L443): takes the lock, calls `push_batch` and `drain`, releases it, then awaits each `send`. No lock is held across an await.
- `drive_hashed` (L499): loops over partitions in ascending order and awaits `output.write` for each (L520).

`pipelined/registry.rs`: `QueueSink::reserve` (L171) awaits a bounded `mpsc` (created at L217) of `ballista.pipelined.queue_capacity` (default 2).
`BatchPartitioner::partition_grouped_take` (DataFusion 56) does one `take` per input batch and returns slices; the coalescer then copies again. That is the double copy.

Confidence: **high** that the mechanisms exist, **low** that the lock or the send order limits real queries.
Would change my mind: a run on 8 or more idle cores with several inputs per task, showing per-input coalescers or concurrent sends beating main by more than noise in `shuffle_bench` or TPC-H.

## 5. Design options

- **A, minimal (recommended):** add `--writer sort|pipelined` to `shuffle_bench`, with no engine change. Risk: low. Regressions: none.
- **B, broader:** finish the pipelined half of #2858 with `push_batch_with_indices`. Allocation falls 12-34% in the model; the CPU benefit is unproven, and DataFusion #27707 looks flat so far. Copying moves under the lock, so the critical section grows. Needs NoahKusaba's agreement.
- **C, architectural:** replace the fixed queues with a gate like DataFusion's `distributor_channels` (block only when every channel is non-empty), or reuse `RepartitionExec`. This targets the actual stall. It means unbounded per-output buffers, so it needs #2672 first, and `RepartitionExec` adds a channel hop and spilling.
- **Not recommended:** per-input coalescers. Memory grows with inputs x outputs x batch size. The project's `pr-review` skill says "A PR that raises memory overhead gets `REQUEST_CHANGES`", including under a non-default config.

## 6. Benchmark strategy

`benchmarks/src/bin/shuffle_bench.rs` exists (VERIFIED) and drives only `SortShuffleWriterExec`. Points the PR must get right:
1. It wraps multi-partition scans in `CoalescePartitionsExec` (L258), giving the writer **one input**. With one input this lock can never be contended. The pipelined path must keep several inputs, with a flag for the count.
2. `--vcores` starts independent tasks, each with its own outputs. That does not create contention either.
3. The writer has no output stream: call `execute_pipelined` with a `PipelinedRegistry` extension, and open and drain every partition concurrently, or the job stalls until the claim timeout (60 s).
4. The APIs look public (`PipelinedRegistry::new`/`open`, `PipelinedShuffleWriterExec::try_new`/`with_task_id`/`execute_pipelined`, `TaskKey`), so no core change should be needed. INFERRED: not compiled.
5. Useful knobs: inputs, queue capacity, a consumer delay for one output. Report rows/s, `write_time`, `repart_time` and peak RSS. `write_time` includes time blocked on sends, so say so.

Questions for the maintainer: in-process consumers only, or Flight too? Is a null result enough to close the lock and send-order parts of the issue?

For any later engine change the project's review checklist asks for TPC-H before/after numbers against `main`.

Local limits: 4 vCPU can run the bench but cannot show contention at 8-16 inputs, and shows no network effects. A rented 16-core machine for a few hours would settle it.

## 7. Correctness risks

Invariants: every row reaches exactly one partition; no lock held across an await; the end marker is sent only after all inputs finish and residual rows are flushed; a failed producer surfaces its error rather than a truncated partition; an output whose consumer left is skipped, and the writer stops once all are closed; unclaimed queues time out; row, batch and byte counts stay right; memory stays bounded.

Existing tests (`pipelined/tests.rs`) cover exactly-once delivery, multiple producers, passthrough, broadcast replay, producer failure, consumer departure, unclaimed queue and empty input.
Needed for an engine change: a slow-consumer test with a bounded-memory assertion, multi-input residual flush, cancellation with sends in flight.

Sibling #2672 (VERIFIED: a grep for `MemoryReservation` and `MemoryConsumer` in `pipelined/` returns nothing). It has clearer user value (a memory limit that is honoured) but makes some jobs that pass today fail, so it needs design agreement first.

## 8. People and process

- No CODEOWNERS file. Active reviewers: andygrove, milenkovicm, comphead (reviewed #2670), plus NoahKusaba and akshaychitneni.
- Sample of six PRs by people without a Member badge. Pages show dates only, and nobody was confirmed as a first-time contributor:

| PR | First human review | Outcome |
|---|---|---|
| #2862 vikrantmehta123 | 1 day | merged after 1 day |
| #2698 ump45nose | 2 days | merged after 22 days, changes requested once |
| #3006 ewoodbury | 2 days | merged after 3 days |
| #3061 ewoodbury (perf) | 7 days | merged the day it was reviewed |
| #2982 samuel7james | 5 days | open after 25 days |
| #3109 bharadwaj-pendyala | same day (triage), review next day | approved, open |

  Median about 2 days (n=6, chosen by hand from recent lists).
- Perf PRs without a win get closed: NoahKusaba closed #2518 himself when SF10 showed no difference.
- andygrove closed his own #1634 (read timings for `shuffle_bench`) in May with no reason given. His earlier benchmark PR #1600 was approved in a day.
- No CLA or DCO check seen. PR template: issue closed, rationale, changes, user-facing changes.

## 9. Effort, hardware, GSoC

- Benchmark PR: 2-4 days including learning the exchange (INFERRED). Full series: 1.5-3 weeks, with a likely null outcome on two of the three ideas.
- Hardware: 4 vCPU for the PR; 8-16 idle cores for a conclusion; two hosts for Flight effects.
- GSoC: DataFusion was an organisation in 2025 only (first-wave report). The 2027 thread, https://github.com/apache/datafusion/issues/28223 , has 4 comments, all from 2026-12-11, no volunteer administrator and no mention of Ballista (VERIFIED). No Ballista GSoC project was found.

## 10. Why it might be rejected

- The numbers may show nothing, leaving a benchmark binary nobody else runs.
- Pipelined mode is experimental, and maintainers are busy with staged TPC-DS.
- Per-input coalescers fail the project's own memory rule.
- The indexed-copy part overlaps #2858 and DataFusion #27707.
- A maintainer could write the benchmark flag quickly (INFERRED), so the value rests on careful analysis.
- Anything that reads like an unreviewed AI submission will be dropped.

## 11. Field summary

| Field | Value |
|---|---|
| Repository | apache/datafusion-ballista |
| Current status | open, unassigned, no comments (VERIFIED) |
| Problem | shared lock, double copy and ordered sends in the pipelined hash writer (VERIFIED) |
| User impact | opt-in experimental mode; published SF1000 total 252.9 s pipelined vs 389.4 s staged, so it matters to those who use it (VERIFIED) |
| Source files | `pipelined/writer.rs`, `pipelined/registry.rs`, `benchmarks/src/bin/shuffle_bench.rs` |
| Suspected root cause | mechanisms confirmed, cost not shown (MEASURED on a model) |
| Proposed investigation | option A, then a run on 8-16 cores |
| Competing work | none direct; #2858 and DataFusion #27707 adjacent |
| AI policy | none in Ballista; DataFusion and ASF rules followed by inference |
| Confidence | high on status and code, medium on the null expectation |

## 12. Proposed score

| Criterion | Score | Reason |
|---|---|---|
| Impact | 5/18 | experimental, non-default |
| Benefit | 2/15 | model shows about 1% or less; only allocation falls clearly |
| Depth | 8/12 | async, backpressure, memory |
| Demand | 9/12 | PMC member asked for the benchmark; no discussion since |
| Reproducibility | 5/10 | mechanism yes, slowdown no |
| Feasibility | 7/10 | bench yes, conclusion needs more cores |
| Ownership | 5/8 | few people work on this module |
| GSoC | 2/7 | no confirmed route |
| Portfolio | 3/5 | good analysis story, weak headline |
| Reviewability | 3/3 | option A is small |
| **Subtotal** | **49** | |

Penalties: unreproducible performance claim -4; hardware (8+ idle cores, network) -2; overlap with #2858 and DataFusion #27707 -2. **Total 41/100.** No policy exclusion, provided the human owns the work.
