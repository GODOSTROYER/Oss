# Verification: tokenizers-2927

Independent check, 2026-12-25 00:08 to 00:22 UTC. Upstream `main` = b54f6462 (unchanged). Verdict: **confirmed, with corrections**. GitHub pages were read through a summarizing fetcher.

## Availability: available, high race risk (VERIFIED)
- #2927: open, no comments, assignee, labels or linked PR; the reporter makes no offer to contribute. zhu-he's repository list shows no tokenizers fork.
- Listings read: 25 most recently updated PRs; searches `shrink`, `long input is:open`, `high-water OR "peak memory" OR "memory usage"`, `release scratch buffers`; authors eust-w (only #2909) and SBrandeis (21 open, none on this); 25 newest issues; last 30 commits under `tk-encode/src` (latest are #2882 and #2917, both Dec 21). Nothing competes. Pushed branches were matched by name only, not opened.
- Missed by the dossier, adjacent only:
  - #2542 (nov3o, open, last push Dec 12, no maintainer reply to three pings): cuts a long input into about 1 MiB chunks. By its description it covers GPT-regex, Whitespace and Bert pre-tokenizers, so not Llama-2 style. If merged it would shrink scratches for split tokenizers. https://github.com/huggingface/tokenizers/pull/2542
  - #2741 (zutotonno, open): bounded BPE cache, 0.23.x line only. https://github.com/huggingface/tokenizers/pull/2741

## Evidence (MEASURED: rebuilt `heapattr` in release mode against the pinned clone and a patched copy)
| Case, 6 MiB | main live / RSS after | prototype live / RSS after |
|---|---|---|
| tiny "a", 1 thread | 256.6 / 206.7 | 8.6 / 14.7 |
| tiny "a", 4 threads | 1006.8 / 794.9 | 14.8 / 27 (3 runs) |
| Llama-2 English, 1 thread | 310.4 / 251.7 | 10.8 / 29.7 |
| **Llama-2 English, 4 threads** | 1215.5 / 962.4 | 17.0 / **132 to 139** (4 runs) |
| **T5, "a" run** | 118.7 / 268.2 | 31.7 / **232.2** |
| BERT English | 66.2 / 51.2 | 9.2 / 27.2 |

MiB. The site profile (144 + 48 + 32 + 24) reproduces exactly. The source matches the root cause: `ScratchGuard::drop` pools whatever size it holds, and `WordCache::insert` stores an over-budget word after clearing. The test constant 65,536 against a real budget of 1,280 is also correct.

Corrections:
1. **Heap released is not RSS released.** The issue is about RSS. The dossier only shows favourable RSS rows, plus a note on BERT and T5. Llama-2 with 4 threads stays about 100 MiB above warm, and T5 on an "a" run barely improves.
   - Llama-2, 4 threads: RSS falls to 33.5 MiB with `MALLOC_MMAP_THRESHOLD_=131072` and 91.8 with `MALLOC_ARENA_MAX=1` (one run each). This points to glibc keeping freed pages (INFERRED).
   - T5: the threshold setting does not help (230.7). Cause not investigated; its peak heap is 497 MiB, so Unigram temporaries are a candidate (HYPOTHESIS).
2. **"Under 0.1 MiB kept" holds only for one thread at multi-megabyte sizes.** Below the cap much stays: 2.0 MiB for 128 KiB of "a" (main 5.0), 6.2 MiB for four threads.
3. **Peak is untouched** (286.6 to 262.6 MiB heap), and lower peak is the reporter's first request. The PR should say it addresses #2927 in part, not "fixes" it.
4. Four-thread peak heap varies between runs (1054.8 in the dossier, 1126.8 here), so it is not deterministic. Retained heap is.

Tests with the patch: 295 passed, 0 failed, 1 ignored (`cargo test -p tk-encode --all-features --lib`, opt-level 1).
Not re-run: id digests, callgrind counts, fault counts, Python wheels, the first-version panic, the "test fails without the fix" check.

## Maintainer interest: plausible, not stated
- Nobody has spoken on #2927. "We'll fix it" was said on #2908, about pool growth, not buffer size.
- ArthurZucker's #2223 line is real, but it is a review remark on an earlier cache design, with a request to benchmark. No reply was visible in the part read. It supports only the cache half.
- SBrandeis on #2889 weighed a permanent table against a small speedup. It is weak support here.
- No rejection or "won't fix" was found for per-buffer caps. #2917 describes neither long inputs nor buffer size.

## Policy: no conflict
CONTRIBUTING.md read. AI help is allowed; unread or undefended PRs are not. The first public step (short human comment, then draft PR) is right. Two additions: the file asks for a real `tokenizer.json` and a concrete use case, so lead with Llama-2; and it asks for short text, so post a few rows, not the full table. The prototype must be understood and reworked by the human.

## Scores
| Criterion | Dossier | Here | Why |
|---|---|---|---|
| Impact | 8 | 7 | v1.0.0 is ten days old; transformers 5.27.1 and its `main` pin `<0.24.0` |
| Benefit | 10 | 9 | Heap result is solid; RSS result depends on model and threads; peak and speed do not improve |
| Depth | 6 | 5 | Good diagnosis, small diff |
| Demand | 5 | 4 | No maintainer statement on this issue |
| Reproducibility | 10 | 10 | Reproduced |
| Feasibility | 9 | 9 | |
| Ownership | 4 | 4 | |
| GSoC | 1 | 1 | Not re-checked |
| Portfolio | 3 | 3 | |
| Reviewability | 3 | 3 | |
| Subtotal | 59 | 55 | |
| Penalties | -5 | -6 | -4 race and unclear interest; -2 cap value, configurability, and whether RSS or heap is the target |
| **Total** | **54** | **49** | |
