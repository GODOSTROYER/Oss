# Verification: arrow-rs-parquet-dict (#11303, #10694)

Independent check, 2026-12-25 00:10-00:18 UTC. Upstream main still `7b381758` (checked with `git ls-remote`). GitHub pages read through WebFetch (summarized).
Timings are per-thread CPU on a shared machine at load 12-18: indicative only.

**Verdict: weakened.** The problem, its root cause and "no competing PR" hold. The recommended "option A, BINARY only, no semantic change" does not hold as described: gathering from the page made small-value BINARY full scans about 15% slower at default dictionary settings.

## a. Availability: `ask_first` is right, but the #10694 / BINARY route is not separately free
- VERIFIED: both issues open, unassigned, no comments. #11303 ends "Happy to work on this."
- VERIFIED: no PR found by `set_dict`, `10694`, `byte_array.rs`, `utf8 validation dictionary OffsetBuffer`, `extend_from_dictionary OR "dictionary gather"`, `dictionary page parquet updated:>2026-11-15` (first page), open `label:parquet` (page 1 of 4), or zhuqi-lucas's PRs. His active fork branches: lazy-dict-skip, feat/decompression-metrics-v2, fix-cached-reader-quadratic-cleanup.
- VERIFIED: full history of `byte_array.rs` and last 15 commits of `offset_buffer.rs`: no fix.
- Option A is the exact design in #11303's body (keep page `Bytes`, build offsets, gather from the slice). Filing it under #10694 does not avoid zhuqi-lucas's stated interest. Ask him before writing A, not only before B.
- Missed overlap: **#12288** (init-js, open since Nov 17) changes about 146 lines of `byte_array.rs`. #12481 also changes 23 lines of `byte_array.rs`, plus the view and dictionary readers. #12903 (Dec 24) touches `byte_array_dictionary.rs`, relevant only to option C.

## b. Evidence
Re-run with the dossier's existing binaries:

| Case | main | page gather | Dossier |
|---|---|---|---|
| 50k x 16 B utf8, 2 rows, CPU us | 191-194 | 97 | 276 / 119 |
| same, instructions | 3.458M | 1.261M (lazy) | 3.459M / 1.161M |
| 256 KiB binaries, uncompressed, ms | 181 | 92-93 | 228 / 111 |
| same, snappy (the issue's configuration) | 276-298 | 191-212 | 323 / 249 |
| uncompressed, glibc told to keep memory | 89 | 46 | 86 / 45 |
| snappy, glibc told to keep memory | 166 | 123 | 198 / 119 |
| parquet-cpp mimalloc, none / snappy | 132 / 172 | - | 129 / 169 |
| parquet-cpp system malloc, none / snappy | 256 / 382 | - | 288 / 408 |

Allocation and peak bytes match the dossier. (The lazy instruction count differs by about 9%; heap-layout effects are my guess, not checked.)

**Problem 1: "the copy is the largest single cause of the gap" is not supported.**
- Keeping freed memory saves 92 ms uncompressed and 110-132 ms snappy. Removing the copy saves 88 ms and about 85 ms. The dossier's own numbers show the same order (142 vs 117; 125 vs 74).
- The two overlap, because the copy also causes about half the page faults uncompressed. No clean ranking is possible.
- With glibc on both sides, `main` is already faster than parquet-cpp. With memory kept, `main` is at or below parquet-cpp's mimalloc time.
- So the ~2x is largely an allocator comparison. The copy is real, removable work, but it must not be posted as "the" answer.
- The headline 228 to 111 ms is the uncompressed file. #10694 uses pyarrow defaults (snappy): 23% there, about 30% in my run.

**Problem 2: option A was never tested on small binaries, and it regresses.**
The dossier lists this under "Not done" but still recommends A first as the simple half. I generated real BINARY files with its harness and compared `main`, `eager` (control) and `lazy` (for BINARY this is page gather, i.e. option A).

| Full scan of 1M rows, default dictionary limit | main | eager | page gather | instructions |
|---|---|---|---|---|
| 1k x 12 B, median of 7 | 4.06 ms | 4.14 | **4.65 (+15%)** | 76.4M to 81.4M (+7%) |
| 50k x 16 B, median of 7 | 5.54 ms | 5.57 | **6.41 (+16%)** | 71.8M to 75.1M (+5%) |

- Page gather was slower than `main` in 7 of 7 rounds for both files, and in 5 of 5 rounds of an earlier run.
- 100k x 64 B and 20k x 1 KiB: no clear difference. 50k distinct 16 B: about 17% faster. Sparse 2-row binary: 177 to 99 us.
- This is the prototype's loop (`try_push`); a tuned loop may recover some of it. Until shown, A needs a size or usage rule, as B does.
- A static rule (page gather only when the average value is long, otherwise decode as today) is the obvious thing to try. INFERRED, not built. It would give up the sparse short-value gain.

Other limits: criterion numbers are too noisy to show neutrality; the harness computes a checksum but never prints it, so output equality rests on the test suites (which the dossier says).

## c. Maintainer interest
- No maintainer has spoken on either issue; no "help wanted" label.
- Nearest signals: etseidl and alamb approved #11168, and etseidl ran benchmarks for #10690 and #12046. That is willingness to review, not a request.
- #12046: sunchao's reviews raised a retained-memory regression and an all-empty-dictionary slowdown (202 to 412 us); the author closed it after more such cases. A 15% small-value slowdown, or a dictionary that holds its page longer, would meet the same scrutiny.
- #10690: etseidl's x86 laptop showed 1.05 on large values; the bot gave 4% each way.
- Validation of unreferenced invalid UTF-8: no maintainer statement found. In #12047 alamb supports rejecting invalid data in a `StringArray`, which B still does for referenced values.

## d. Policy
- No exclusion. Disclosure and ownership rules are as the dossier says.
- Underplayed: alamb closed #11366 on Oct 30 under the AI policy, objecting to PRs "opened very shortly after issues are filed" and asking contributors to pick one issue at a time. The Arrow guide also says "AI agents should never tag or ping maintainers."
- AGENTS.md says to coordinate with another contributor "before proceeding". First public step should be the question to zhuqi-lucas on #11303, together with or before the attribution on #10694. No `take` until he answers.

## e. Scores

| Criterion | Dossier | Mine | Why |
|---|---|---|---|
| Impact | 9 | 7 | DataFusion defaults to views; #10694's shape is not produced by the arrow-rs writer; sub-millisecond per chunk at default limits |
| Benefit | 12 | 9 | 23-30% on the issue's snappy configuration; small binaries regress |
| Depth | 7 | 7 | |
| Demand | 5 | 4 | no maintainer has spoken |
| Reproducibility | 9 | 9 | reproduced again |
| Feasibility | 9 | 8 | A needs a two-case rule after all |
| Ownership | 5 | 4 | |
| GSoC | 2 | 1 | no route |
| Portfolio | 4 | 4 | |
| Reviewability | 2 | 2 | |
| **Subtotal** | 64 | **55** | |

Penalties: -5 zhuqi-lucas's stated interest covers option A too; -3 no maintainer position; -3 measured regression on small binaries at default settings; -1 UTF-8 decision (B only). **Total 43.**

## Not checked
Private work by zhuqi-lucas; pages 2-4 of open parquet PRs; aarch64; a tuned version of option A. The dossier's test-suite runs were not repeated.
