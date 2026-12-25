# Dossier: tokenizers-2927 - memory kept after one long encode

Last checked: 2026-12-24 23:35 UTC. Labels: VERIFIED (fetched this session), MEASURED (run this session), INFERRED, HYPOTHESIS, UNVERIFIED.
GitHub pages were read through a summarizing fetcher, so quotes from issue and PR pages are as that tool returned them. Quotes from repository files come from the raw files.

## 0. Bottom line

- Open and unclaimed as of the last check. The bug is real, small, fully explained, and wider than the issue says.
- The issue shows one artificial input (6 MiB of "a"). The same retention happens with **ordinary English on Llama-2-style tokenizers** (no pre-tokenizer, so the whole document is one word): 50 bytes kept per input byte. Tokenizers that do split words keep about 9.5 requested bytes per input byte. MEASURED.
- A local prototype (about 65 lines plus tests) cuts kept heap from 248 MiB to under 0.1 MiB, with identical ids on 10 workloads. MEASURED.
- **The main risk is a race.** The maintainer fixed the sister report #2908 himself in two days and closed an outside draft in favour of his own PR. The human should comment first, quickly, and with data he does not have.
- Good for a first credited fix. Weak for GSoC: Hugging Face is not a GSoC organization.

## 1. Status today

| Item | Finding | Label |
|---|---|---|
| Issue | https://github.com/huggingface/tokenizers/issues/2927, open, opened 2026-12-24 by zhu-he | VERIFIED |
| Comments, assignee, labels, linked PRs | None of each. A "Backlog" status shows near the title | VERIFIED |
| Reporter's intent | Asks for lower peak RSS and for release of most extra memory while keeping cached results, possibly with a configurable limit. No offer to contribute seen | VERIFIED |
| Reporter | zhu-he lists the deepseek-ai organization on the profile; no fork of tokenizers seen, 0 PRs in this repo | VERIFIED (affiliation as shown, not confirmed) |
| Default branch | `main` = b54f6462d17b09c387754d32fd86f51db597224e, unchanged at 23:35 UTC | VERIFIED (`git ls-remote`) |

PR searches, all through the web listing (VERIFIED):
- `2927`: 0 results. `retain buffer oversized`: 0 results.
- `scratch pool`: 13 results. Only #2917 (merged) and #2909 (closed) concern pool memory; #2716 (open, stale) is about fork safety.
- `memory retention OR RSS OR scratch`: first 25 of 107. `word cache`: first 25 of 57. Nothing on point.
- Author zhu-he: 0. Author SBrandeis, newest 25: none after #2926. Author McPatate, newest 25: none on point.
- PRs created since Dec 23: #2928, #2926, #2925, #2923, #2921. None on point.
- Newest 25 open PRs: none on memory retention. Remote branch names searched for scratch/memory/rss/retain/trim: `normalize-scratch` and `fix/scratch-pool-fork-lock` matched by name; contents not opened.
- History of `scratch_pool.rs` on `main`: last changes are #2917 and #2882, both Dec 21. No indirect fix.

## 2. Contribution and AI policy

File: https://raw.githubusercontent.com/huggingface/tokenizers/main/CONTRIBUTING.md (read in full, VERIFIED). AGENTS.md, CLAUDE.md, a PR template, CODEOWNERS and copilot instructions all return 404 on `main`; the huggingface/.github repository paths tried (PR template, CONTRIBUTING.md, AGENTS.md) return 404 too.

Decisive text:
- "**No AI slop.** Using a model to help is fine. Opening a PR you have not read, do not understand, and cannot defend is not."
- "**You are responsible for the code you push.** If you cannot explain every line of your diff, why it is correct, and what it breaks if it is wrong - do not open it as ready for review."
- "**Keep it a draft** until you are genuinely committed to understanding the codebase and proposing a proper fix."
- "**Fix the cause, not the symptom.**" and "**Tests come with the fix.** ... But adding a bunch of unitary tests is never gonna be a great solution."
- "We don't want 500 lines long AI description of the issues. So as much as possible, please speak with code, minimal".
- "Anything claiming to be faster must come with numbers, and the numbers must come from [tokbench]" and "Byte-exactness of output ids is non-negotiable".

**Settling the disagreement: `restricts_autonomous`.** Both first-wave reports quoted the same sentence. AI help is explicitly allowed and no disclosure is required, but a PR no human has read and understood is explicitly unwelcome. That rules out an autonomous submission and permits an assisted one. Not a policy conflict for this plan.

Useful precedents (VERIFIED): #2909 disclosed an AI assistant and no one objected; #2761 noted AI assistance and was approved by a maintainer. Voluntary one-line disclosure is therefore safe and advisable.
Organization-wide caution: huggingface/transformers AGENTS.md says users who open many agent-found edge-case bug PRs "will get blocked across the entire huggingface organization".

There is no rule on claiming or assignment, and no CLA or DCO text in CONTRIBUTING.md.

**First public step (the human, personally):** a short comment on #2927 with the attribution table from section 3, the Llama-2 finding, and one question: is SBrandeis already on it, and is a fixed per-buffer cap acceptable? Then a draft PR.
**An AI assistant may** help investigate, test and review. **It may not** post, or stand in for the human's understanding of the diff. The prototype patch is AI-written: the human should write or rework the change until every line can be defended.

## 3. Reproduction

Pinned at b54f6462 (1.0.2-dev.0), rustc 1.97.0, glibc 2.39, 4 vCPU Intel Xeon 2.10 GHz VM, transparent huge pages set to `madvise`. Scripts and commands: `/home/user/Oss/oss-engineering/investigations/tokenizers-2927/README.md`.
**Noise:** seven or so other agents shared the machine (load average 12 to 18). CPU times are indicative only. Heap bytes, page faults, instruction counts and id digests are the evidence to rely on.

### 3.1 The issue's own case (MEASURED)

Requested heap comes from a wrapping allocator; the 6 MiB input is still held in each row.

| Case, 6 MiB of "a" | Live heap warm | Live heap after | Peak heap | RSS warm | RSS after | RSS peak |
|---|---|---|---|---|---|---|
| 1 thread, `main` | 8.6 | 256.6 | 286.6 | 12.5 | 206.8 | 236.6 |
| 4 threads, `main` | 8.6 | 1006.8 | 1054.8 | 12.5 | 791.0 | 820.8 |
| 1 thread, prototype | 8.6 | 8.6 | 262.6 | 12.5 | 14.7 | 212.6 |
| 4 threads, prototype | 8.6 | 14.8 | 1030.8 | 12.6 | 27.0 | 798.3 |

MiB. 10,000 short encodes afterwards change nothing; dropping the tokenizer frees it. This matches the reporter's figures (about 200 and 790 MiB).

Retention is linear: 40.2, 40.1, 40.0, 41.3 and 41.3 bytes per input byte at 64 KiB, 256 KiB, 1 MiB, 6 MiB and 12 MiB.

### 3.2 Heap profile: who holds it (MEASURED)

Same case, live allocations of 64 KiB or more after the encode:

| MiB | Buffer | Allocated at (under `tokenizers/tk-encode/src/`) |
|---|---|---|
| 144 | `entries` (24 bytes per input byte) | `models/bpe/convert.rs:192` |
| 48 | `cold` queue (8 bytes per input byte) | `models/bpe/merge_hot_cold_queue.rs:104` |
| 32 | `symbols` | `models/bpe/merge_hot_cold_queue.rs:72` |
| 24 | word cache `spilled_buffer` | `utils/word_cache.rs:230` |

These sum to 248 MiB, which equals the growth measured without site tracking (256.6 - 8.6).

**Correction to the first wave.** A-ml-infra.md explained the RSS as entries plus the cold queue. The cold queue is reserved but never touched here, because this model has no merges. The RSS is entries 144 + the touched part of symbols 24 + spilled ids 24 = 192 MiB, as A-ai-inference.md inferred.

### 3.3 Real tokenizers (MEASURED, 6 MiB input, 1 thread)

| Tokenizer | Text | Kept heap, bytes per input byte | RSS warm -> after, `main` | RSS after, prototype |
|---|---|---|---|---|
| Llama-2 (no pre-tokenizer) | English (`big.txt`) | 49.9 | 29 -> 252 | 30 |
| Llama-2 | Synthetic Chinese | 41.0 | 29 -> 207 | not run |
| DNABERT-2 (Whitespace) | Random DNA | 49.0 | 14 -> 242 | 19 |
| GPT-2 | "a" run | 54.5 | 30 -> 286 | 32 |
| Llama-3 | Random DNA | 47.6 | 125 -> 329 | not run |
| GPT-2 | English | 9.5 | 30 -> 57 | 28 |
| Llama-3 | English | 9.5 | 125 -> 135 | 125 |
| BERT | English | 9.5 | 16 -> 51 | 27 |
| T5 | English | 10.9 | 43 -> 89 | 73 |
| XLM-R | English | 10.9 | 300 -> 329 | not run |

- For ordinary split text the largest kept buffer is `pre_tokens`: 8 bytes reserved per input byte (`tokenizer/pipeline/pre_tokenizer.rs:155`), mostly untouched, so the RSS effect is smaller than the heap figure.
- Prototype RSS for BERT and T5 stays above warm although live heap returns to about warm. INFERRED: glibc keeps freed pages.
- A long text without added tokens is one chunk even with threads (`parallel.rs:302-360`), so the default feature set does not avoid this.

### 3.4 Published Python wheels (MEASURED, RSS in MiB, 6,000,000 characters, text freed)

| Case | 0.23.2 warm -> after | 1.0.1 warm -> after | 1.0.1 after dropping tokenizer |
|---|---|---|---|
| Llama-2, English | 49 -> 104 | 60 -> 269 | 74 |
| GPT-2, "a" run | 50 -> 94 | 55 -> 299 | 52 |
| GPT-2, English | 52 -> **466** | 59 -> 82 | 72 |

**Honest reading:** it is a regression only when a very long "word" reaches BPE. On GPT-2 with English, 1.0.1 keeps far less than 0.23.2.

## 4. Root cause

Confidence: **high**.

1. `ScratchGuard::drop` returns an `EncodeScratch` to the pool whatever its size (`tokenizer/pipeline/scratch_pool.rs:136-142`, `put` at 101-117). PR #2917 bounded how many scratches are kept (256), not how large.
2. Every working buffer is cleared, never shrunk; this is deliberate ("Every buffer here is cleared, never reallocated", `models/bpe/model.rs:208`). Sizes follow the longest word (`convert.rs:189-193`) or the longest text (`pre_tokenizer.rs:144-155`).
3. A separate accounting bug in `WordCache::insert` (`utils/word_cache.rs:213-231`): when a word does not fit the budget it clears the buffer, then stores the word anyway. One word over the budget (16 * 65,552 = 1,048,832 ids, about 4 MiB) breaks the budget: 24 MiB was measured. `clear()` keeps the capacity.
4. Why tests missed point 3: the tests use `SPILLED_BUDGET = 1 << 16` (`word_cache.rs:540`), but `WordCache::new(1 << 6)` has a real budget of 1,280. `the_spilled_buffer_never_outgrows_its_budget` therefore checks a limit 51 times too loose.

Falsifiers: live heap staying high with buffers released on return (the prototype shows it does not); large live allocations outside these buffers (the site list shows none).

Peak memory is a separate matter: `entries` (24 B) and `cold` (8 B) per byte exist at once during the encode. Fixing retention does not lower the peak much (286.6 -> 262.6 MiB heap).

## 5. Design options

**A. Minimal (recommended).** On return to the pool, free any buffer above a fixed size; do not cache a word larger than the whole cache budget.
- Benefit: section 3. Word cache and all short-input reuse stay intact.
- Risk: repeated long inputs allocate again each time (section 6). An identical word of over 1,048,832 ids is no longer answered from the cache.

**B. Broader.** A, plus a configurable limit (asked for in the issue), or trim only after N smaller encodes, plus a lower peak (for example dropping `cold` once drained, or a smaller `Entry`).
- Risk: public API and hot merge code. The "after N encodes" variant does not help an idle pool: scratches in other slots are never revisited.

**C. Architectural.** Cut long texts at safe boundaries before encoding, which bounds every buffer and adds parallelism. McPatate's stack (#2637, draft, stale) already does this for some tokenizers. Not ours to take; it also makes no cuts when a normalizer is present.

**Recommendation:** A, as two small PRs or one PR with two commits. Offer the peak reduction as a follow-up only if the maintainer wants it.

Prototype: `/home/user/Oss/oss-engineering/investigations/tokenizers-2927/prototype-optionA.patch`. Cap of 1 MiB per buffer (HYPOTHESIS: a sensible value; it needs tuning). It triggers above roughly 128 KB of text for split tokenizers, or a 43 KB word for BPE.

## 6. Cost of option A, and benchmark strategy

Instruction counts, callgrind, 100,000 encodes including load (MEASURED, two runs each):

| Input | `main` | Prototype | Extra per encode |
|---|---|---|---|
| 1 byte, GPT-2 | 1,169.3M / 1,168.9M | 1,175.1M / 1,175.2M | about 60 instructions, roughly 3% of a 2,000-instruction encode |
| 100 bytes, GPT-2 | 1,751.4M / 1,753.0M | 1,758.8M / 1,757.2M | about 40 to 75 instructions, under 1.5% |

The 13 capacity checks could be replaced by one check on the largest buffers. Worth doing: #2917 was tuned on exactly the empty and tiny-word cases.

Repeated long inputs (MEASURED, page faults per encode, THP off; system time indicative):

| Input | Faults, `main` | Faults, prototype | System time | User time |
|---|---|---|---|---|
| GPT-2, 400 KB | 0 | 0 | no change | noise |
| GPT-2, 6 MB | 0 | 2,578 | +3 to 5 ms | about 36 ms |
| Llama-2, 3 MB | 1,768 | 17,905 | +20 to 29 ms | about 830 ms |

So the cost for back-to-back multi-megabyte inputs was about 3% for Llama-2 and about 10 to 15% for GPT-2 at 6 MB. At 400 KB and below no fault increase appeared for GPT-2; Llama-2 at 400 KB went from 4.5 to 11 faults (THP on). This trade-off must be stated in the PR.

What a maintainer will expect:
1. tokbench `encode` before and after, with CPU and OS, ids verified. **Not run here.**
2. tokbench `measure memory`: live heap after load and after encode, in an isolated child. This is the project's own tool for this metric. **Not run here**; whether it can feed a multi-megabyte single document was not checked.
3. `cargo bench -p tk-serialize --bench scratch_scaling` (empty, tiny-word, distinct, repeated; 1 to 256 threads), the benchmark used in #2917. **Not run here**: timing on this loaded VM would not be credible.
4. The heap table for the issue's reproducer, and one Llama-2 row.

## 7. Correctness risks

Invariants:
- Ids must not change. MEASURED: digests were identical between `main` and the prototype on all 10 GPT-2 and Llama-2 workloads.
- **`starts`, `flags` and `later` must be freed together.** `split_on_bits` checks only `starts.len()` before growing all three (`pre_tokenizer.rs:148-152`). My first version freed them one by one and panicked on the next short encode ("range end index 4 out of range for slice of length 0"), on every tokenizer with a pre-tokenizer I ran. This is the trap in the obvious fix.
- `split_on_bytes` and `tags` size by `len`, so replacing the whole Vec is safe; `shrink_to` alone would not free anything without truncating first.
- Release must happen on the panic path too (the guard's `Drop` already covers it) and before the lock-free `put`.
- Fork safety and lock freedom from #2917 stay as they are. INFERRED: freeing in `Drop` adds an allocator call that was not there for large buffers.

Existing tests that matter: `a_warm_scratch_reuses_the_same_allocations`, `a_warm_sequence_reuses_the_same_span_buffers`, `the_word_cache_outlives_the_encode_call`, `a_panicking_holder_still_returns_its_scratch`, and the eviction tests in `word_cache.rs`.
Four eviction tests failed at first with the cache change, because their filler is over the real budget (section 4, point 4). They pass once the constant matches the real budget.

New tests needed: one long input leaves the pool small, for three pipeline shapes, and later short and long encodes still give the same ids; one over-budget word is not cached and evicts nothing. Both exist in the prototype. The first fails when the release call is removed (checked). Result with the patch: `cargo test -p tk-encode --all-features --lib`: 295 passed, 0 failed, 1 ignored. Other crates, bindings, clippy and `make feature-matrix` were not run.

## 8. People and process

- Reviewer in practice: **SBrandeis** (author of #2917 and most of this area). ArthurZucker and McPatate were asked to review #2917; he merged it the same day with no visible review. No CODEOWNERS file.
- Indirect signals that this fix is wanted (VERIFIED, via page reader):
  - ArthurZucker on #2223, Jul 23: "I think we should prevent the cache from adding very long sequences." That supports the cache half of option A.
  - SBrandeis on #2889, Dec 21, questioned whether 64 to 512 KiB of extra memory was worth a few percent of speed.
  - SBrandeis on #2908: "Thanks for reporting! We'll fix it".
  - None of these is about #2927 itself.

Sample of seven outside PRs (chosen for relevance, not random; VERIFIED):

| PR | Opened | First maintainer response | Outcome |
|---|---|---|---|
| #2882 regex contention | Dec 16 | Dec 17 | Merged Dec 21; maintainer simplified it |
| #2875 Qwen splitting | Dec 16 | Dec 17 | Merged Dec 17 |
| #2862 WordPiece limit | Dec 13 | Dec 14 | Merged Dec 14 |
| #2889 Bloom filter | Dec 17 | Dec 21 | Draft; memory cost questioned |
| #2761 trie copies | Nov 24 | Nov 27 | Approved, then forgotten and superseded by #2862 |
| #2909 scratch pool growth | Dec 19 | Dec 21 | Closed: "Closing in favor of #2917." |
| #2895 `encode_into` | Dec 18 | none by Dec 24 | Open |

First response took 1 to 4 days in six cases; three of seven merged. #2909 is the closest match to our situation.

PR essentials: draft first, short description, before/after numbers with CPU and OS, a regression test, focused diff. No CLA/DCO text found.

## 9. Effort, hardware, GSoC

- Effort: 2 to 4 human days: 1 to understand the pool, the merge scratch and the cache; 0.5 to 1 to write and test; 1 for tokbench and `scratch_scaling` on a quiet machine; the rest for review. INFERRED.
- Hardware: any x86-64 or Apple laptop. High thread counts help the scaling benchmark, but the maintainer has run those himself.
- GSoC: VERIFIED against the program's organization lists for 2024, 2025 and 2026: Hugging Face is not listed (the only text match is DeepChem's description). No 2027 thread was looked for. Indirect value only.

## 10. Why it might be rejected

1. SBrandeis fixes it himself first. He has done exactly that, to an outside draft, on the sister issue.
2. "One tokenizer per process will reuse those buffers." Retention is a deliberate design, and repeated multi-megabyte inputs do get slower.
3. The cap is a magic number, and the issue asks for a configurable one. That can stall on API design.
4. The change adds instructions to the tiny-encode path he has just optimized.
5. The maintainer may prefer to solve it with input splitting (#2637).
6. The headline input is artificial. Lead with Llama-2 on English to answer that.

If it is taken before we start, useful leftovers are: the over-budget cache insert and its mis-sized test constant, a peak-memory reduction, or a review of his PR against the `starts`/`flags`/`later` trap.

## 11. Field-by-field

| Field | Value | Label |
|---|---|---|
| Repository | huggingface/tokenizers, Rust workspace in `tokenizers/` | VERIFIED |
| Issue | https://github.com/huggingface/tokenizers/issues/2927 | VERIFIED |
| Status, last checked | Open, no comments, no assignee, no PR; 2026-12-24 23:35 UTC | VERIFIED |
| Problem | A pooled scratch keeps its peak size until the tokenizer is dropped | MEASURED |
| User impact | Long-lived services on v1 that see an occasional very long input lose about 200 MiB per 6 MiB, per concurrent encode, up to 256 scratches | MEASURED per scratch; service impact INFERRED |
| Reach | crates.io: 1.0.0 had 85,455 downloads since Dec 15. PyPI: 251M downloads last month, all versions; the 1.x share was not measured. transformers 5.27.1 pins `<0.24.0`, so it does **not** use v1 yet; vLLM 0.35.0 requires `>=0.23.3`, which permits it | VERIFIED |
| Source files | `scratch_pool.rs`, `pre_tokenizer.rs`, `models/bpe/{model,convert,merge_hot_cold_queue}.rs`, `utils/word_cache.rs` | VERIFIED |
| Existing implementation | Lock-free pool of 256 slots, count bounded, size not | VERIFIED |
| Root cause | Section 4, high confidence | MEASURED |
| Proposed investigation | Tune the cap; run tokbench encode and memory, and `scratch_scaling`, on a quiet machine | - |
| Possible implementation | Option A | MEASURED prototype |
| Benchmark strategy | Section 6 | VERIFIED tools, not run |
| Correctness risks | Section 7 | MEASURED |
| Effort | 2 to 4 human days | INFERRED |
| Hardware | Ordinary laptop | INFERRED |
| Maintainer activity | Same-week, mostly one person | VERIFIED, sample of 7 |
| Related PRs | #2917, #2909, #2365, #2223, #2637, #2716, #2895 | VERIFIED |
| Competing work | None found | VERIFIED for the searches listed |
| Contribution rules, AI policy | Section 2, `restricts_autonomous` | VERIFIED |
| GSoC | Not a GSoC organization in 2024 to 2026 | VERIFIED |
| Confidence | High on diagnosis, medium on availability lasting | - |

## 12. Proposed score

| Criterion | Score | Reason |
|---|---|---|
| Production impact | 8 / 18 | Real, in the released v1, but needs very long inputs, and transformers still pins 0.x |
| Measured benefit | 10 / 15 | 248 MiB of kept heap to near zero; peak barely moves; no throughput gain |
| Technical depth | 6 / 12 | Allocator-level diagnosis and coupled buffers, but a small diff |
| Maintainer demand | 5 / 12 | No maintainer has spoken here; indirect signals are good |
| Reproducibility | 10 / 10 | Deterministic heap counts |
| Feasibility | 9 / 10 | Prototype works; quiet-machine benchmarks remain |
| Ownership potential | 4 / 8 | Small team that owns this code closely |
| GSoC | 1 / 7 | No route |
| Portfolio | 3 / 5 | Clear before/after story, widely known project |
| Reviewability | 3 / 3 | Small, focused |
| **Subtotal** | **59** | |
| Penalty: unclear maintainer interest and high race risk | -4 | The #2909 precedent |
| Penalty: unclear requirements | -1 | Fixed or configurable cap, and its value |
| **Total** | **54** | |

## 13. Not verified

- tokbench, `scratch_scaling`, bindings tests, clippy and the feature matrix were not run.
- macOS, musl, jemalloc and mimalloc behaviour was not tested.
- Search listings were read one page at a time, so a badly titled competing PR could be missed.
- How often production inputs reach these sizes is unknown.
