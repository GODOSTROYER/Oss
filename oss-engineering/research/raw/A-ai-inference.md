# A - AI inference systems: screening and opportunities

Date of research: 2026-12-24 (UTC). Labels: VERIFIED = fetched or run in this session (URL given); INFERRED = reasoned from verified facts; UNVERIFIED = seen only second-hand.
Method note: GitHub pages were read through a summarizing fetcher, not the JSON API. Wording inside quotation marks below comes from raw files unless marked "(via page summary)". Listing pages show 25 rows and usually hide the Development panel, so competing work was searched separately by keyword.

## 0. Bottom line

- Best target: **huggingface/tokenizers**. Rust, CPU-only, v1 is a freshly rewritten engine, one maintainer (SBrandeis) reviews outside performance PRs within about a day in the two cases read in full, and the perf bar is explicit (tokbench).
- Best single opportunity: **tokenizers #2927** (memory retained after one long encode). Reproduced here on `main`; two separate causes located in code. Filed today, so it is a race risk.
- Second: **tokenizers #1573** (truncation still encodes the whole input in v1). 0.23.1+ had an early exit (PR #1990); it is absent from the v1 pipeline. Measured here.
- vLLM, SGLang and TensorRT-LLM have huge traffic but most performance work needs a GPU. vLLM CPU-side work is crowded and quickly claimed.
- None of the assigned projects was found in the GSoC 2025 or 2026 organization lists. This domain does not directly serve the GSoC goal; OpenVINO Toolkit (in both lists) is the adjacent GSoC-eligible org.

## 1. Screening

### 1.1 huggingface/tokenizers - DEEP DIVE
- Status (VERIFIED): active, branch `main`, HEAD b54f646 dated 2026-12-24 ("bump main to 1.0.2-dev.0"). Tags v0.23.3, v1.0.0, v1.0.1. v1.0.1 release PR #2925 closed 2026-12-24. 91 open issues. https://github.com/huggingface/tokenizers/issues
- Languages: Rust workspace, PyO3 and Node bindings. Release build of the umbrella crate plus a small binary took 54 s on this machine (VERIFIED, run here).
- Rules (VERIFIED, https://raw.githubusercontent.com/huggingface/tokenizers/main/CONTRIBUTING.md):
  - "Anything claiming to be faster must come with numbers, and the numbers must come from [tokbench](https://github.com/huggingface/tokbench)."
  - "Byte-exactness of output ids is non-negotiable: a faster tokenizer that moves a single id is a broken tokenizer."
  - "Tests come with the fix." and "Keep it a draft until you are genuinely committed to understanding the codebase".
  - No CLA or DCO text found in CONTRIBUTING.md. No assignment convention stated.
- AI policy: restricts_autonomous. "**No AI slop.** Using a model to help is fine. Opening a PR you have not read, do not understand, and cannot defend is not." Also "If you cannot explain every line of your diff ... do not open it as ready for review." and "We don't want 500 lines long AI description of the issues." No AGENTS.md / CLAUDE.md on main (404).
- Community (VERIFIED, listing of 25 most recently updated merged PRs excluding SBrandeis, ArthurZucker, McPatate, dependabot): the large majority are outside contributors, merged Oct-Dec 2026, spanning fixes, docs and perf.
  - #2882 perf, jthomson04: opened Dec 16, first maintainer comment Dec 17, approved and merged Dec 21. https://github.com/huggingface/tokenizers/pull/2882
  - #2875 perf, jthomson04: opened Dec 16, approved and merged Dec 17. https://github.com/huggingface/tokenizers/pull/2875
  - Counter-evidence: several outside perf PRs sit without human review (#2895 since Dec 18, #2889 since Dec 17, #2915 since Dec 21, #2741, #2803). Stale bot is active. For #2908 a contributor draft (#2909) was closed in favour of a maintainer's own fix (#2917).
- Maintainers care about memory: in #2882 SBrandeis's approval reports RSS deltas next to throughput.
- GSoC: Hugging Face not in the 2025 or 2026 org lists.
- Perf richness: 5.

### 1.2 safetensors/safetensors (moved from huggingface/safetensors) - MAYBE
- Status (VERIFIED): CONTRIBUTING on the old path links to `safetensors/safetensors`; the new URL serves issues and PRs. Active: many merges Dec 14-19 2026. Highest tag seen by my filter: v0.8.0 (issue text refers to 0.9.0; release date not checked). 64 open issues.
- Rust + PyO3; builds easily here with CPU torch.
- AI policy: disclosure_required. "We accept PRs that are made with the help of an AI model, but would appreciate if you fill out the AI model-related fields in the description." The PR template asks for model, version and (if AI-developed) prompts. https://raw.githubusercontent.com/huggingface/safetensors/main/CONTRIBUTING.md
- No CLA/DCO ("Sign your commits if your organization requires it (optional otherwise)"). Issue first for features and spec changes.
- Community: 25 PRs with "perf" in the title: merged ones are all by McPatate or TaKO8Ki. Outside perf PRs #1040 (ZenAlexa, since Nov 29) and #922 (bistack, since Nov 11) are open; #1040 shows no human review.
- The perf work is dominated by two insiders restructuring the same code (`byte-mover`), so outside changes will conflict.
- Perf richness: 3.

### 1.3 ggml-org/llama.cpp - MAYBE
- Status (VERIFIED): very active, `master`. Now has semver tags (v1.2.0 highest seen) besides bNNNNN builds. C/C++; CPU build is realistic on 4 vCPU (INFERRED; not built here).
- AI policy: restricts_autonomous plus disclosure. The older, stricter policy is gone. AGENTS.md now says: "AI-generated code is allowed. The user is 100% responsible for every line, however it was produced." and "If you are a fully autonomous agent operating without human oversight (e.g. openclaw-based): do not contribute to this repository." The agent must get user confirmation before each commit, push, PR or comment; use `Assisted-by:`, never `Co-authored-by:`; add a footer naming the agent on public text; fill in "AI usage disclosure". "Violation of these rules can result in a ban." https://raw.githubusercontent.com/ggml-org/llama.cpp/master/AGENTS.md
- Contribution rules: new contributors "Limit your open PRs to 1"; no trivial fixes; bug-fix PRs need a reproducible issue and usually a regression test; perf PRs need full `llama-bench` output with hardware named. No CLA/DCO found in the part of CONTRIBUTING.md read.
- Community: 25 recently merged "ggml-cpu" PRs: most are badged Contributor, many from hardware vendors (Fujitsu, IBM and similar handles). Outside CPU work is accepted.
- Perf richness: 4, but CPU kernels are contested and gains must hold across many CPUs. We have one 4-vCPU x86 box, so claims would be narrow.
- GSoC: not in 2025/2026 org lists.

### 1.4 vllm-project/vllm - MAYBE (skip for a first contribution)
- Status (VERIFIED): extremely active; v0.36.0rc2 is the highest tag seen. Python/CUDA, plus a growing Rust frontend and Rust bench client.
- AI policy: restricts_autonomous. AGENTS.md: "**Human accountability.** Pure agent PRs are not allowed. The human submitter must understand and defend the change end-to-end, review every changed line, and run the relevant tests." "Breaching these rules can result in automatic banning." docs/contributing/README.md also requires disclosure in the PR and commit trailers. https://raw.githubusercontent.com/vllm-project/vllm/main/AGENTS.md , https://raw.githubusercontent.com/vllm-project/vllm/main/docs/contributing/README.md
- DCO required. RFC practice for larger changes.
- Build: Rust frontend and Python-only tests plausible on CPU; full engine is GPU-centric. Performance measurements must use Python 3.14.4+ or 3.13.13+ (docs/contributing/agent-workflow.md).
- Community: listing pages did not render review timing. No statistic claimed.
- Perf richness (CPU-verifiable): 3. Interesting CPU areas (KV cache manager in Rust, RFC #72875) are owned by ZJY0516 with several unanswered offers of help.

### 1.5 triton-inference-server (server + core) - MAYBE
- Status (VERIFIED): active. README on `main`: "The current release is version 2.76.0 ... corresponds to the 26.12 container release". Runtime code lives in `triton-inference-server/core`.
- CLA required: signed form sent to triton-cla@nvidia.com. No AI policy found (server: no AGENTS.md/CLAUDE.md/copilot file on main; no AI text in CONTRIBUTING.md). core repo not checked for such files.
- Community (VERIFIED, 25 recent closed PRs in core): outside contributors get perf work merged: #546 (jcuquemelle, opened Nov 20, approved Dec 3 and merged Dec 16), #531/#532 (kozistr), #535 (iis-MarkKuang), #533 (vstrimaitis). But #536/#537 (drnextgis, open since Oct 21-22) show only bot review. Expect weeks.
- Build: heavy CMake/vcpkg style dependency build, or the CI container; not tried here. C++ with CPU-only unit tests exists.
- Perf richness: 4 (scheduler, rate limiter, filesystem, response cache are CPU code).
- `triton-lang/triton` is unrelated: "a language and compiler for writing highly efficient custom Deep-Learning primitives". GPU kernel compiler (MLIR). Lit tests run on CPU, performance cannot be verified here. Skip.

### 1.6 sgl-project/sglang - SKIP
- Active; v1.0.1 highest tag seen. No AI policy found: AGENTS.md, CLAUDE.md, CONTRIBUTING.md 404 on main; the contribution guide at https://docs.sglang.io/docs/developer_guide/contribution_guide has none, only "You are responsible for any code or content you upload." (via page summary). `.claude/rules/` exists in the repo.
- CI needs a trusted user to trigger. Issue tracker flooded with same-day machine-style bug reports. Performance claims need GPUs.

### 1.7 NVIDIA/TensorRT-LLM - SKIP
- Active; v1.4.0rc8 highest tag seen. DCO mandatory. AGENTS.md: "Never attribute AI tools in sign-off line." No other AI-contribution policy found in CONTRIBUTING.md or AGENTS.md. CUDA required to build and run: infeasible here.

### 1.8 GSoC
VERIFIED by downloading https://summerofcode.withgoogle.com/api/program/2025/organizations/ (185 orgs) and `/2026/` (183 orgs) and searching names and descriptions: no vLLM, SGLang, llama.cpp/ggml, Hugging Face, NVIDIA Triton. OpenVINO Toolkit is in both. 2027 orgs are not announced in anything I saw.

## 2. Opportunities, best first

### 2.1 tokenizers #2927 - memory stays high after encoding one long string
https://github.com/huggingface/tokenizers/issues/2927 - open, Backlog, no assignee, opened 2026-12-24 by zhu-he, no comments seen.
- Reporter: 6 MiB of "a" takes RSS from ~6 to ~235 MiB peak, stays near 200 MiB until the tokenizer is dropped; 4 threads leave ~790 MiB. 0.23.2 fell back to ~5 MiB. Asks for lower peak and a bounded or configurable retention.
- REPRODUCED HERE on `main` b54f646 (4 vCPU x86_64, release build, minimal one-token BPE, no pre-tokenizer):

| stage | 1 thread RSS / HWM (MiB) | 4 threads RSS / HWM (MiB) |
|---|---|---|
| warm | 6 / 6 | 6 / 6 |
| after 6 MiB per thread | 200 / 236 | 784 / 835 |
| after 10,000 short encodes | 200 / 236 | 784 / 835 |
| after drop | 8 / 236 | 88 / 835 |

  One run each. Harness: /tmp/claude-0/s/710034618274/scratchpad/rss (temporary).
- Causes read in code (paths under tokenizers/tk-encode/src):
  1. `tokenizer/pipeline/scratch_pool.rs`: `ScratchPool::put` returns an `EncodeScratch` whatever its size. PR #2917 bounded the NUMBER of scratches (256), not their bytes.
  2. `models/bpe/convert.rs::convert_queue` does `entries.reserve(sequence.len())` and `queue.clear(sequence.len())`. `Entry` is six u32 = 24 bytes, cold keys 8 bytes, so 32 bytes reserved per input byte of a single pretoken.
  3. `utils/word_cache.rs::WordCache::insert`: when `spilled_buffer.len() + len > spilled_budget` it clears the buffer, then unconditionally extends it. One word longer than the budget therefore exceeds the budget, and `clear()` never gives capacity back. This looks like a distinct accounting bug.
- INFERRED arithmetic for the reproducer: entries 144 MiB + symbols ~24 MiB + spilled ids ~24 MiB = 192 MiB, against 194 MiB measured. Needs confirmation with a heap profile.
- Scope: (a) do not cache a word whose ids exceed the budget; (b) trim or drop oversized buffers on `put`, keeping the word cache; (c) optionally lower the peak. Two or three small PRs.
- Competing work: none found. Searched PRs for "2927" (0 results) and "scratch" (first 25 of 53). #2741 is a cache change for the 0.23 branch only. #2716 is about fork safety.
- Maintainer signal: none on this issue yet. The same reporter's #2908 was fixed by SBrandeis in two days (Dec 19 -> 21).
- Risks: SBrandeis may simply fix it; trimming must not slow the hot path (tokbench at 1 to 256 threads was used for #2917); worst case is a pretoken-free or very long pretoken input, so impact on common models with splitting pre-tokenizers is smaller and must be measured.

### 2.2 tokenizers #1573 - truncation encodes everything first; early exit lost in v1
https://github.com/huggingface/tokenizers/issues/1573 - open since 2024-07-19, label Feature Request, no assignee, last comment 2025-05-27.
- Maintainer signal: ArthurZucker, May 2025: implementing it is "not hard at all" (via page summary). McPatate then merged PR #1990 (Apr 2, 2026) for 0.23.x, which skips remaining splits once max_length is reached (-16% to -28% in its benchmarks). Issue #2035 (pair inputs, ~15 s and >10 GB) was closed as fixed by it.
- v1 state (VERIFIED in code): `encode_one` -> `encode_sequence_with` never looks at truncation; `post_process` calls `truncate_pair` on the full token vector (tokenizer/pipeline/mod.rs). `encode_into` with truncation set also takes this path. The docs roadmap lists stride/overflow as missing but I found no mention of the lost early exit.
- Measured here with PyPI wheels, GPT-2 tokenizer, random lowercase words, max_length 512, best of 7:

| input | 0.23.3 | 1.0.1 |
|---|---|---|
| 4 KB | 1.271 ms | 0.010 ms |
| 40 KB | 17.6 ms | 0.184 ms |
| 400 KB | 281 ms | 2.62 ms |
| 4000 KB | 3437 ms | 26.8 ms |

  v1 is about 100x faster in absolute terms, yet cost is still linear in input although only 512 ids are kept. The upper bound of the win at 400 KB is roughly 2.6 ms -> ~0.01 ms. (0.23.3's early exit runs after full pre-tokenization, which is why it is also linear.)
- Design cautions: SBrandeis said the 0.23.2 pair result (#2590) was wrong and v1 matches 0.22.x; an early cap must not reintroduce that odd-budget LongestFirst difference (PR #2597, which re-added the cap, was closed). Must stay exact for left truncation, added tokens, normalizers and pairs. To beat linear cost the pre-tokenizer must also stop early; McPatate's open PRs #2637/#2638/#2641 on splitting at safe pre-token boundaries are adjacent.
- Competing work: none found that restores it in v1 (searched "1573 / early stop / max_length", 21 PRs, and "truncation", first 25 of 72). #2604 (stride/windows, SBrandeis draft, stale) overlaps in area. #2895 changes `encode_into` with truncation.
- Next step: comment on #1573 with the v1 numbers and a proposed contract before coding.

### 2.3 triton core - S3 model repository: modification-time walk (part 3 of server #9029)
https://github.com/triton-inference-server/server/issues/9029 - open, Oct 21 2026, no assignee, no comments seen.
- Three causes reported: HeadBucket on every call; duplicate HeadBucket in `IsDirectory`; `ModelTimestamp` -> `GetPathModifiedTime` visiting every file at 7-8 requests each. VERIFIED on main: `src/filesystem/api.cc` line 232 calls `CheckClient(path)`; `s3.h` `CheckClient` and `IsDirectory` each issue `HeadBucket`.
- Taken: causes 1 and 2 by PR #536 (89 -> 41 requests for 3 models), concurrency by PR #537 (request count unchanged at 1098), both by the reporter drnextgis.
- Left: use one recursive `ListObjectsV2`, which returns `LastModified`, for the timestamp walk. No PR seen for this part. Ask the reporter first; he may intend to do it.
- Verifiable here with MinIO: request counts are deterministic. The server build is the hard part; #536's author compiled only `api.cc` and `s3.h` against the AWS SDK.
- Risks: no maintainer response on the issue, #536/#537 unreviewed for two months, CLA paperwork.

### 2.4 vLLM #47601 - Rust image preprocessing slower than Python
https://github.com/vllm-project/vllm/issues/47601 - open, label performance, no assignee, last comment 2026-12-13.
- waynehacking8 (Nov 6): 1280x720 median 6.72 ms Python default, 10.4 ms Python with CPU normalize, 22.4 ms Rust. He notes the Rust figure includes JPEG/base64 decode, which Python's timer excludes, so the gap is overstated.
- Maintainer signal: Isotr0py asked for a benchmark command (Aug 11); nobody has asked for a speed fix yet.
- CPU-only work: make the comparison like-for-like, profile, then optimize resize/normalize in the upstream crate (smg-project/llm-multimodal), which is a different repo whose rules were not checked.
- Competing work: PR #51922 (bench subcommand) and SMG PRs #10383, #10519 are referenced. My PR keyword search was too broad to exclude others. Several people are active on the thread.
- Treat as a measurement project first; do not promise a speedup.

## 3. Rejected or not available

| Item | Why |
|---|---|
| tokenizers #2908 concurrent memory growth | Fixed by #2917 |
| tokenizers #2725 BPE folds with affixes | PR #2803 open; a commenter also asked for it |
| tokenizers #2764 dense tables sized by max id | PR #2789 open |
| tokenizers #2818 bytes instead of str | A contributor measured no gain (+0.11% / -3.09%) |
| tokenizers #2719 bytes API | Labelled post-v1; a feature, not perf |
| tokenizers #2854 training tracker | Assigned to SBrandeis; most rows already have PRs |
| tokenizers BertNormalizer speedups | SBrandeis stack #2893, #2899-#2906 |
| tokenizers `encode_into` template allocations | PR #2895 open |
| safetensors #1071 Windows commit under pread | PR #1072 referenced; Windows only |
| safetensors #564 zero-copy save | Maintainer says done; in-memory path is PR #1040 |
| safetensors #1039 LTO | Reporter offered the PR and awaits maintainers; trivial |
| llama.cpp #34862 CPU flash-attention decode | Author plus several people with PRs (#35106, #35128, #35550) |
| llama.cpp #4218 grammar sampling | BoteanuConsulting offered a decoded-code-point cache on Dec 21 and awaits an answer. Re-check in some weeks; good CPU-verifiable topic |
| llama.cpp #17611 llama-bench threads | PRs #29301 and #23905 in review; no agreed behaviour |
| vLLM #71938 ShmTensorArena copy | IneshReddy249 has a prototype and the reporter's blessing |
| vLLM #72875 Rust KV cache manager | Owned by ZJY0516, draft #72882 |
| triton core rate limiter lock coupling | PR #560 open |
| Most open vLLM `performance` issues, SGLang and TensorRT-LLM perf trackers | Need NVIDIA or AMD GPUs |

## 4. Gaps
- Release dates were not fetched; versions come from git tags sorted by my own pattern, which may miss tags.
- Listing pages do not show assignees or linked PRs; issue pages do. "None found" means the searches named above, not an exhaustive check.
- SGLang's contribution guide was read only through the summarizer. triton core's own CONTRIBUTING/AI files were not checked.
- The RSS and truncation measurements are quick single-machine checks, not tokbench runs, and must be redone properly before being quoted upstream.
- vLLM and SGLang review latency for outsiders was not measured.

Upstream clones created: /home/user/upstream/huggingface__tokenizers and /home/user/upstream/safetensors__safetensors (unmodified).
