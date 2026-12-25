# polars-25707: independent verification

Checked 2026-12-25 00:02-00:10 UTC. main was still `09801af683a14848180c37bd8a3166f6703ba6e5` (`git ls-remote`), the SHA the dossier used.
GitHub pages were read through a summarising fetcher. Timings are indicative (load 16-18 on 4 vCPU); byte counts are deterministic.

**Verdict: confirmed.** Cause, regression and wire compatibility all hold. Availability stays `ask_first`. Score is slightly inflated: 50, not 54.

## a. Availability (VERIFIED)
- Issue open; labels A-serde, P-low, accepted, performance; no assignee, no linked PR, last activity LoicEm 2 Jun 2026.
- `serializable_plan.rs`, `pl_serialize.rs`, `buffer.rs` histories and the last 35 commits on main: no fix. The encoding block on live main is identical to the clone.
- PR searches, none competing: `serialize_bytes OR DataFrameSerdeWrap OR serializable_plan` (2, both merged 2025); open `pickle` (4); open `label:A-serde` (0); `serialization slow LazyFrame updated:>2026-06-01` (2, both Delta/Iceberg); open by nameexhaustion + `serialize` (1, Delta); open by title `rmp_serde OR IPC LazyFrame` (0); author LoicEm (0).
- NEW: LoicEm has a fork, github.com/LoicEm/polars. It has one branch, `main`, whose head d127ffdc is an ordinary upstream commit (#27835) of 2 Jun 2026, the day of the offer. So no work was pushed there in almost 7 months. Local work is still invisible, so a courtesy question is still needed.
- hallmeier/polars: anonymous access refused, so no public fork could be read.
- #31740 (Arrow union serde, open, unreviewed): its file list could not be read. Its description does not touch this encoding, but it changes the DSL schema hash.

## b. Evidence
Re-run with the dossier's scripts (100k x 50 f64 instead of x 100):

| Wheel | size ratio | dumps | loads | u8=127 | u8=128 |
|---|---|---|---|---|---|
| 1.35.2 | 1.000 | 1.3x | 1.6x | 100,612 | 100,612 |
| 1.36.1 | 1.499 | 8.6x | 19.5x | 100,663 | 200,663 |
| 2.2.0 | 1.499 | 11.2x | 21.1x | 100,673 | 200,673 |

- `cc ff cc ff` seen again in 1.36.1 and 2.2.0. The step at 128 cannot come from noise, warm-up or a debug build: these are release wheels, and it is a byte count.
- Source agrees: `collect_seq` over `&[u8]` at py-1.36.0, 1.36.1 and main; absent at py-1.35.2. The tag shows it was already in 1.36.0, one patch release earlier than "first seen in 1.36.1".
- Wire compatibility: all 8 cases pass on unmodified 1.36.1 and 2.2.0.
- `codec_bench` rebuilt and re-run (3 reps): same output sizes, same peak heap, same ranking. Encode 2034 to 46 ms; decode 3252 to 120 ms (one chunk), 98 ms (16 MiB).

NEW, stronger than the model: `bin` payloads read by the real, unmodified 2.2.0 wheel, 160 MB frame, fresh process, 2 runs each:

| Payload | CPU s | peak RSS growth |
|---|---|---|
| today's integers | 2.60 / 2.22 | 439 / 334 MB |
| bin, one chunk | 0.44 / 0.45 | 712 / 712 MB |
| bin, 16 MiB chunks | 0.33 / 0.31 | 335 / 335 MB |
| bin, 1 MiB chunks | 0.28 / 0.27 | 315 / 315 MB |

So option B is supported on the real decode path, and option A alone roughly doubles decode memory for released readers. Option A's own reader was not tested in a real build.

Weak points:
- No patched Polars was built, by the dossier or by me. The write-side gain rests on 1.35.2 and the model.
- "Peak heap below today's" (option B) holds for decode only. In the model, encoding with 16 MiB chunks peaks at 134.2 MB, the same as today, against 80 MB with one chunk. Probably output `Vec` growth (INFERRED), but it should be measured in a real build.
- The model excludes the IPC buffer that the real writer also holds.
- Not re-run: `03_scaling.py`, including the 1.35.2 vs 2.2.0 RSS comparison.

## c. Maintainer interest
- For: `accepted`; nameexhaustion called it an optimization opportunity. #21847, also A-serde, accepted and P-low, was fixed by a first-time contributor with disclosed Codex use and merged in one day (#28568).
- Against: "very low priority"; no design agreed; ritchie46 explained the gap as inherent to a generic protocol. nameexhaustion suggested chunking, not a byte encoding. No sign of a refusal was found.
- A maintainer who sees "regression from #25190" may simply fix it: #20605, a similar report, was fixed by nameexhaustion quickly (closed 9 Jan 2025).

## d. Policy
AI_POLICY.md, contributing guide and PR template read at the SHA. The dossier reports them correctly; no exclusion. The first step (human comment on the issue) is right. AI may help draft issue comments if a human reviews and edits them, but PR prose may not be AI-generated.
The PR template also has a line telling AI agents to identify themselves. That does not relax the ban on agents in AI_POLICY.md.
Order suggested: build the patch and measure it locally first (not public), then comment, so the offer is concrete.

## e. Scores
| Criterion | Dossier | Mine | Why |
|---|---|---|---|
| Impact | 7 | 6 | Narrow: large in-memory frames inside a pickled LazyFrame |
| Benefit | 12 | 11 | Large and measured, but not on a patched build |
| Depth | 5 | 4 | A few lines of serde plus a chunk size |
| Demand | 6 | 6 | Accepted, but P-low and no agreed design |
| Reproducibility | 10 | 10 | |
| Feasibility | 8 | 8 | |
| Ownership | 3 | 2 | One-off; `Buffers` is the only follow-up |
| GSoC | 1 | 1 | Not re-checked |
| Portfolio | 4 | 3 | Good story, small change |
| Reviewability | 3 | 3 | |
| Subtotal | 59 | 54 | |
| Penalties | -5 | -4 | P-low -2; LoicEm -1 (offer stale, fork empty); compatibility -1 |
| **Total** | **54** | **50** | |
