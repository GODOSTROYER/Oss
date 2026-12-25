# Verification: ballista-2674

Independent check, 2026-12-25 00:17 to 00:42 UTC. Upstream HEAD re-read with `git ls-remote`: still `dae068a`.
VERIFIED = fetched or run by me this session. Timings are indicative only (shared 4 vCPU, load 6-17).

## Verdict: weakened (the dossier's recommendation stands, two of its supporting claims need correcting)

Available, low upside, small benchmark-first PR at most. Not a flagship.

## a. Availability: `available` is right (VERIFIED)

- #2674 and #2672: open, no assignee, label, comment or linked PR.
- Searches the dossier did not run: `pipelined` page 2 (the dossier stopped at 25 of 55), `PipelinedShuffleWriterExec` (3 hits, all merged andygrove PRs), `queue_capacity OR backpressure OR "head-of-line"` (10, none relevant), `writer` by last update (25 of 158), `shuffle benchmark` (25 of 94), PRs created since 2026-12-23, and all three pages of the open-PR list (64 open). No competing PR.
- `pipelined` page 3 read too (5 merged PRs, none relevant), so all 55 results are covered. Not read: later pages of `writer` and `shuffle benchmark`.
- #2904 (Dandandan) edits the other shuffle writers, not the pipelined one.
- #2858: open, unassigned, no comments, and no statement by NoahKusaba that he will do it.
- #2843 (auto mode): milenkovicm wants to do it, had no time for release 56. No PR.
- `git log` on `pipelined/` and `shuffle_bench.rs`: nothing implements this.

## b. Evidence

Source reading confirmed: shared `Mutex<BatchCoalescer>` per output, copy under the lock, ordered awaited sends, all inputs of a task spawned concurrently, `shuffle_bench` collapsing the scan to one input. The API needed for option A is `pub` and re-exported (read, not compiled).

### Re-run (model rebuilt from the dossier's source, plus one env var that sends a fraction of keys to one value)

1. Stall test, 4 inputs, 64 outputs, capacity 2: shared and fanout both read 3,178,496 rows. Reproduced exactly. Rows delivered by fanout: 2,965,504 (dossier 2,973,696), so that column is not strictly deterministic. Per-input coalescers delivered FEWER rows to other outputs (2,326,528 vs 2,859,008); the dossier has this in results.txt but does not say it.
2. Contention at lower load was HIGHER than the dossier reports: 16 outputs 3.6-5.6% (dossier 2.5-3.0%), 64 outputs 2.1-3.0% (dossier 0.9-1.2%). An oversubscribed machine hides contention, so the measured figures are neither an upper bound (as the model's header comment says) nor stable.
3. `convoy_sim.py` output reproduced exactly.
4. Per-input vs shared coalescers. My first run always ran shared first and showed per-input faster in 12 of 12 pairs. Repeated with alternating order, 6 pairs per case, that disappeared:

| Outputs | Inputs | Wall median, shared | Wall median, per-input | Per-input faster |
|---|---|---|---|---|
| 16 | 4 | 1.02 s | 0.91 s | 4 of 6 |
| 16 | 8 | 0.78 s | 0.79 s | 4 of 6 |
| 64 | 4 | 0.84 s | 0.98 s | 0 of 6 |
| 64 | 8 | 0.85 s | 1.02 s | 0 of 6 |

   No gain at 16 outputs, slower at 64. This supports the dossier.

### Problems

- **"1% or less" holds only for uniform keys.** The model and the simulation both spread rows evenly. Same simulation with one hot output (lock cost fitted to the dossier's own numbers, 7.3 us + 52 ns per row), share of producer time lost to the lock:

| Outputs | Rows in hot output | 4 inputs | 8 inputs | 16 inputs |
|---|---|---|---|---|
| 16 | 0% | 0.4% | 1.0% | 2.8% |
| 16 | 25% | 1.3% | 13.8% | 56.7% |
| 16 | 50% | 5.5% | 50.4% | 75.1% |
| 64 | 25% | 0.5% | 2.0% | 29.4% |
| 64 | 50% | 1.4% | 25.0% | 62.2% |

  This is a simulation with infinitely fast consumers. In a real job the hot output's single consumer may be the limit first, which would erase the gain. The real-code model with the same skew showed no extra contention here, but it got only about 1-2 cores, so it could not. Skew is the one untested case where the issue's premise could hold; a benchmark needs a skew option.
- The stall test covers a consumer that never reads. The case the issue cares about, temporary stalls, was inconclusive. So "concurrent sends do not help" is shown for a full stall only.
- Only one of the two send designs in the issue was modelled. The issue names "a `FuturesUnordered` or a per-output task". INFERRED: a per-output task adds buffering, so it acts much like a larger queue capacity.
- The issue's third idea, wrapping the input in `RepartitionExec`, was not modelled. andygrove wants to know if it is "close enough to drop the writer's own hash path". That is a simplification goal and could succeed without any speedup.
- DataFusion #23269: the 0.5% total is right, but the page gives no reason for closing. The dossier implies one. That run also showed lower peak memory on the branch (11.8 vs 13.4 GiB), one run only.
- DataFusion #27707: still flat on TPC-H SF1 and TPC-DS SF1, no reviewer comment, last activity 2026-11-25.

## c. Maintainer interest

- Real but not urgent. andygrove wrote the issue and asks for the benchmark: "Add the pipelined writer to the shuffle benchmark, then try the three changes above against it." That is option A plus experiments, so a benchmark-only PR does not close #2674.
- comphead raised it in review as "(unverified, needs a benchmark)". Two months of silence since.
- Declining signal for per-input coalescers: andygrove requested changes on #2518 over unbounded coalescer memory and said Comet's per-partition coalescers did not scale to high partition counts. The pr-review skill text on memory overhead is quoted correctly.
- On #2520 NoahKusaba conceded that performance findings need real benchmark runs, which fits a benchmark-first approach.

## d. Policy

- No exclusion. `take` rule and "assignment not required" confirmed in CONTRIBUTING.md. DataFusion's AI policy page does not say whether subprojects are covered; the dossier states this correctly.
- The dossier underplays one line of that policy: several PRs in a short period, especially from first-time contributors, may be treated as spam. This matters if this PR is one of several.
- First step: right. Suggest running the numbers first and commenting with them, since a bare statement of intent adds little to a quiet issue.

## e. Scores

| Criterion | Dossier | Mine | Why |
|---|---|---|---|
| Impact | 5 | 4 | opt-in, experimental; option A changes no engine code |
| Benefit | 2 | 1 | no speedup measured by anyone; per-input slower at 64 outputs |
| Depth | 8 | 6 | 8 fits the full series, not the recommended benchmark flag |
| Demand | 9 | 8 | explicit request, no discussion since |
| Reproducibility | 5 | 4 | mechanism yes, slowdown no |
| Feasibility | 7 | 6 | conclusion needs more cores |
| Ownership | 5 | 4 | mode's future depends on #2843 |
| GSoC | 2 | 1 | datafusion#28223: no administrator, no Ballista |
| Portfolio | 3 | 2 | likely a null result |
| Reviewability | 3 | 3 | small |
| Subtotal | 49 | 39 | |

Penalties: performance claim not reproduced -4; needs 8-16 idle cores -2; overlap with #2858 and DataFusion #27707 -1 (option B only). Total 32 (dossier 41).
