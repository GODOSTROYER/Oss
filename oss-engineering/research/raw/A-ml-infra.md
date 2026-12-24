# A - ML infrastructure screen (2026-12-24 UTC)

Scope: huggingface/transformers, huggingface/datasets, pytorch/pytorch, bentoml/BentoML, mlflow/mlflow, kubeflow/kubeflow, kserve/kserve. Adjacent repos added by me: huggingface/tokenizers, huggingface/xet-core, kubeflow/pipelines.

Labels: VERIFIED = fetched or executed this session. INFERRED = my reading of verified facts. UNVERIFIED = not checked.
Caveat on method: GitHub pages were read through WebFetch, which summarises. Issue and PR text below is paraphrase unless quoted. "No linked PR" claims come from the page header plus the PR searches I name; GitHub's Development sidebar often said "No branches or pull requests" even when the page header listed a PR, so I did not rely on the sidebar alone.

## 1. Bottom line

1. Two opportunities pass every filter. I reproduced both on this machine:
   - datasets: extend the just-merged TorchFormatter fast path (#9386) to the NumPy, JAX and TF formatters, which a maintainer suggested in the approving review.
   - tokenizers #2927: about 200 MiB of scratch memory retained after one long input.
2. Everything else that looked good was claimed, had an open PR, was reserved for the maintainers' team, or was in a repo whose rules exclude outside bug-fix PRs. That is the main finding for this domain: AI-assisted contributors pick up well-specified ML-infra perf issues within hours to days.
3. Best sustained-engagement target: **huggingface/tokenizers** (Rust, CPU-only, performance is the product). huggingface/datasets is second: outside perf PRs do merge, but the queue is crowded and the maintainers say they prefer writing most changes themselves.
4. GSoC: only Kubeflow (its own org) has a record here. The sibling report `G-org-history.md` found no Hugging Face, PyTorch, MLflow or BentoML org or project in 2024-2026. The best engineering targets and the GSoC targets in this domain do not overlap.

## 2. Release status (VERIFIED, PyPI JSON API)

| Package | Latest | Uploaded |
|---|---|---|
| transformers | 5.27.1 | 2026-12-11 |
| datasets | 5.2.0 | 2026-11-09 |
| torch | 2.16.0 | 2026-12-17 |
| mlflow | 3.19.0 | 2026-12-21 |
| kserve | 0.21.0 | 2026-09-25 |
| bentoml | 1.4.40 | 2026-10-23 |
| kfp | 2.18.3 | 2026-12-02 |
| tokenizers | 1.0.1 | 2026-12-24 |
| hf-xet | 1.8.2 | 2026-12-08 |

## 3. Repository screen

### huggingface/datasets - deep_dive
- Active, default branch `main`. Python. Installed from the `main` zip and ran here in seconds.
- Rules (https://raw.githubusercontent.com/huggingface/datasets/main/CONTRIBUTING.md, AGENTS.md):
  - "In practice, **we prefer to implement most code changes ourselves**."
  - "**Issues and pull requests that originate only from a static analysis of the codebase are not welcome.**"
  - Work only on `help wanted` issues, or an issue you opened that a maintainer approved. Only 2 open issues carry `help wanted`, neither about performance (https://github.com/huggingface/datasets/issues?q=is%3Aissue+is%3Aopen+label%3A%22help+wanted%22).
  - Standalone PRs are for "a short change with real impact". Perf needs "before and after numbers on a realistic workload". AGENTS.md: "Don't submit performance PRs without proof."
  - Every bug PR must say whether the bug was met in real use or found by static analysis. Repeat low-quality submitters may be blocked.
  - No CLA/DCO text seen in the parts of CONTRIBUTING I read.
- AI policy: **permissive with accountability**. "You do not need to disclose whether you used AI to help write a contribution, and using AI to help write code is fine. What matters is that you understand and can explain everything you submit."
- Outside PRs: the listing of the 25 most recently updated merged PRs shows many authors other than lhoestq. Seven merged on Dec 23 alone. Perf example read in full: #9386, opened Dec 22, approved and merged Dec 23 by lhoestq. Counter-example: #9192 (perf, opened Nov 27) has no review after four weeks. A search for perf-type words gives 592 PRs, and the closed-unmerged variant of that search showed 115 still open.
- What gets rejected or stalls: closed-unmerged perf-type PRs include #8033 (deque), #7750 (unpacking), #6711 (3x text preprocessing) and #8291 (33 comments). I read titles only, so reasons are UNVERIFIED.
- Perf richness 4/5.

### huggingface/tokenizers (adjacent, my addition) - deep_dive
- Active, default branch `main`. v1.0.0 and v1.0.1 were both released 24 Dec 2026 (https://github.com/huggingface/tokenizers/releases). Rust core plus Python and Node bindings. The published crate compiled here in 31 s.
- Rules (https://raw.githubusercontent.com/huggingface/tokenizers/main/CONTRIBUTING.md): "Anything claiming to be faster must come with numbers, and the numbers must come from [tokbench]". "Byte-exactness of output ids is non-negotiable". Tests come with the fix. Keep PRs as drafts until ready. No assignment convention, CLA or DCO found in that file.
- AI policy: **permissive with accountability**. "**No AI slop.** Using a model to help is fine. Opening a PR you have not read, do not understand, and cannot defend is not." Also: "We don't want 500 lines long AI description of the issues."
- Outside PRs: 25 most recent merged PRs are mostly by SBrandeis. Others include jthomson04, stephantul, cimeister, divya0795, 0xtch, akaszhu. #2882 (jthomson04, Contributor, perf): opened Dec 16, maintainer comment Dec 17, approved and merged Dec 21. 163 PRs are open.
- Perf richness 5/5.
- Risk: the maintainer often fixes reports himself, quickly. #2908 (memory growth) was opened Dec 19 and fixed by his own PR #2917 on Dec 21; an outside PR for the same problem, #2909, was closed.

### huggingface/xet-core (adjacent, my addition) - maybe
- Active Rust project (last commit seen 2026-12-21, #1139). `decompress`, shard-cache and HTTP-client perf issues are CPU-verifiable, and `benches/compression_bench.rs` exists.
- AI policy: no ban. CONTRIBUTING.md says issues and PRs "that come only from a static analysis of the codebase, with no real-world failure behind them, will usually be closed." The same rule covers "running an AI agent or analysis tool". I classify this as permissive with limits.
- **Reserved work.** The open perf issues carry `holiday-backlog`, described as "Self-contained task picked for the team's end-of-2026 backlog". A maintainer wrote on #964: "It is now labelled `holiday-backlog` so that someone on the team can pick it up; whoever does will assign themselves." Treat #1081, #853, #875, #964, #1110, #1018 as not available now. Re-check in January 2027: items the team did not finish could then be asked about.
- Outside merges exist, mainly k1nkreet (Contributor, many merged PRs), plus SylvainCorlay, sohailshk, voropaevv.

### pytorch/pytorch - maybe
- Active, default branch `main`. C++/Python. Full source build on 4 vCPU / 15 GB is slow and memory-tight (INFERRED, not attempted). Python-only changes on a CPU nightly are practical.
- Rules (https://raw.githubusercontent.com/pytorch/pytorch/main/CONTRIBUTING.md): "Unless you have write access to the repo, you should never send a PR that doesn't have a corresponding issue with the "actionable" label, unless a maintainer pre-approved it". An unassigned issue is one where they seek community help. PRs pass a bot review before a human one. CLA check exists.
- AI policy: **restricts_autonomous plus disclosure** (https://raw.githubusercontent.com/pytorch/pytorch/main/AI_POLICY.md): "*AI-generated content in comments, issues, or PRs must be clearly disclosed and contained*". "*We do not accept contributions created by fully autonomous agents*".
- The `actionable` label is the clearest maintainer signal of any repo here. Filtering `actionable` + no assignee + `module: performance`, minus cuda/rocm/pt2, returned 11 issues; every CPU-relevant one I opened already had someone working on it (section 5).
- Perf richness 4/5, but contested.

### huggingface/transformers - skip
- Active, `main`. Python. Perf work is dominated by model code and GPU paths.
- Rules: work only on your own issue labelled `triaged`, or `contributions-welcome` / `New model`. Only 7 open issues have `contributions-welcome`; 4 are exporter bug trackers and none is CPU data-path perf. Standalone perf PRs need proof on a published checkpoint or default config, with hardware stated.
- AI policy: permissive with accountability; AGENTS.md warns that users who open many agent-found edge-case PRs "will get blocked across the entire huggingface organization". Damage there would also hurt datasets and tokenizers work.

### mlflow/mlflow - skip for code PRs, maybe for issue work
- Active, `master`. Python, runs easily with SQLite/PostgreSQL/MySQL. Real store-query problems exist (perf richness 4/5).
- **Structural blocker** (https://raw.githubusercontent.com/mlflow/mlflow/master/CONTRIBUTING.md): the process table says bug reports are implemented by the "MLflow team"; outside PRs are for feature requests labelled `ready` + `enhancement` **and assigned to you**. DCO sign-off is required.
- AI policy: no contributor-facing section found in CONTRIBUTING.md. CLAUDE.md asks for a `Co-Authored-By` trailer when Claude Code authors changes. ISSUE_POLICY.md: bugs found by "inspecting, probing, or fuzzing the source code (manually or with AI tools)" with no real workload are treated as hardening suggestions and may be closed. Classified permissive.
- My search for `ready`, unassigned, no closing PR, perf-type words returned 2 issues, neither about performance.
- Merged perf-type PRs in the 25-row sample are by maintainers and the mlflow-app bot, with devYRPauli (community label) and joelrobin18 as exceptions.

### kubeflow/kubeflow - skip (landing page)
- Not archived. The README says it "serves primarily as a gateway to Kubeflow subprojects and shared project metadata" and that "Kubeflow development happens in the individual subproject repositories." Code lives in kubeflow/pipelines, trainer, katib, spark-operator, sdk and others.
- AI policy (https://www.kubeflow.org/docs/about/ai_policy/): "If a contribution is substantially generated or refactored by AI" it must be disclosed in the PR or by an `Assisted-by:` / `Co-authored-by:` footer. "Do not blindly submit AI outputs." Classified disclosure_required.
- DCO required.
- GSoC: the 2026 page (https://kubeflow.org/events/upcoming-events/gsoc-2026) said participation was awaiting confirmation when written; `G-org-history.md` lists Kubeflow as its own org in 2024-2026. No 2027 page seen by that sibling report.

### kubeflow/pipelines (adjacent) - maybe
- Go/Python/TypeScript. PRs from non-members are **auto-closed** unless they reference an issue with the exact `ready` label, set by a maintainer or OWNERS approver.
- One search page (25 of 89 matches) showed 3 `ready` issues, none about performance. #16728 (list APIs accept unbounded filters) and #14094 (ReadArtifact redundant calls, stale) are nearest; neither is `ready`.
- Relevant mainly for GSoC positioning.

### kserve/kserve - skip
- Active, `master`. Go controllers plus Python server. Recent merges are mostly LLMInferenceService control plane.
- AI policy: none found. I checked CONTRIBUTING.md, AGENTS.md and the PR template; the template says to leave out agent output such as "Generated with" lines, bot summaries and session links.
- Review of outside PRs is slow: #6054 (TCP_NODELAY fix, reporter-confirmed) was opened in August and is still open; its issue was auto-closed as stale and reopened more than once.
- Substantial changes need a design document (kserve/community CONTRIBUTING.md).

### bentoml/BentoML - skip
- Not archived, but quiet. The 15 most recently merged PRs run back to Aug 21; the newest merged Nov 17, and most are docs, CI or skills. A BentoCloud deprecation banner was merged Oct 28 (#5764) and BentoCloud was removed from the docs. The reason is not on the pages I read. Several bug reports from Dec 21-23 show no comments.
- AI policy: none found in CONTRIBUTING.md or the PR template. AGENTS.md, CLAUDE.md and copilot-instructions.md return 404.
- INFERRED: reduced maintenance. Poor place to build a multi-month record.

## 4. Opportunities that qualify

### 4.1 datasets: fast path for uniform nested lists in NumpyFormatter, JaxFormatter, TFFormatter
- Origin: PR #9386 (merged 2026-12-23) fixed this for torch only, closing #9363. lhoestq's approving review said: "Lgtm ! I wonder if we can do the same for numpy/jax/tf too." https://github.com/huggingface/datasets/pull/9386 , https://github.com/huggingface/datasets/issues/9363
- Problem: after `map`, `filter`, `remove_columns` etc. on an IterableDataset, values reach the formatter as Python lists. `_recursive_tensorize` then converts each scalar separately and stacks at every level.
- Code (VERIFIED on `main`): `src/datasets/formatting/np_formatter.py`, `jax_formatter.py`, `tf_formatter.py`, method `_recursive_tensorize`. All three still have the per-element branch for `list`/`tuple`. `torch_formatter.py` has the new `_get_uniform_primitive_spec` guard to mirror.
- **My measurement** (VERIFIED; datasets 5.2.1.dev0 from `main`, Python 3.13, Xeon 2.10 GHz, 4 vCPU, best of 3 passes; synthetic data; TF not tested):

| Format | Workload | map only | map + format | format only |
|---|---|---|---|---|
| numpy | 3x64x64 int lists, 200 rows | 0.118 ms/ex | 17.98 ms/ex | 0.620 ms/ex |
| numpy | input_ids + attention_mask, 512 each, 2,000 rows | 0.024 | 1.437 | 0.088 |
| jax (CPU) | 3x64x64, 5 rows | 0.204 | 298.5 | 10.94 |
| jax (CPU) | 2x512 tokens, 20 rows | 0.046 | 26.6 | 0.284 |

  One image through `NumpyFormatter.recursive_tensorize`: 18.43 ms, versus 0.53 ms for `np.asarray` on the same list, with equal values and dtype.
- **Semantics trap** (VERIFIED by running both on small inputs): a bare `np.asarray` is not equivalent.
  - Same result: uniform int, float, bool.
  - Different: mixed `[1, 2.5]` (object now, float64 with asarray), empty lists (object vs float64), ints beyond int64 (object vs float64), ragged lists (object now, ValueError with asarray).
  - So the change needs the exact-type and rectangular guard from #9386, **plus** an integer-range check for NumPy. I did not test how torch, JAX or TF treat out-of-range ints.
- Scope: about 1-3 days. NumPy first, then JAX/TF, or one PR if the maintainer prefers.
- Competing work: searched PRs for `NumpyFormatter`, `(jax OR numpy OR tf) formatter`, and open PRs for `jax OR numpy OR tensorflow OR tensorize` (page 1 of 5). None does this. suraajsamanta has only #9386. jinsunghub asked on Dec 17 whether to include the other formatters, before the torch PR merged. #9049 speeds up a different path (Arrow column extraction).
- Eligibility: there is no open issue for it, so it goes in as a standalone perf PR with realistic before/after numbers, citing the review comment. Use a documented workflow (streaming tokenisation), not a formatter microbenchmark, and state truthfully how it was found.
- Risks: the comment is one day old, so someone may already be on it. lhoestq may do it himself. Several open PRs edit NumPy dtype behaviour (#8519, #8504, #8501, #8470, #8562), so conflicts are possible.

### 4.2 tokenizers #2927: RSS stays high after one long string
- https://github.com/huggingface/tokenizers/issues/2927 - opened 2026-12-24 by zhu-he. No assignee, label or comment. A PR search for `2927` returned 0 results, and no title among open PRs created after Dec 22 mentions memory.
- **Reproduced here** (VERIFIED) with the issue's own Rust program against tokenizers 1.0.1:

```
warm             VmRSS:     5916 kB  VmHWM:     5916 kB
after 6 MiB      VmRSS:   204600 kB  VmHWM:   241364 kB
after 10k short  VmRSS:   204600 kB  VmHWM:   241364 kB
after drop       VmRSS:     7452 kB  VmHWM:   241364 kB
```

  The reporter also gives about 790 MiB retained with four threads (not reproduced by me), and says 0.23.2 could release this memory without dropping the tokenizer.
- Root cause (code read at b54f6462; the arithmetic is INFERRED, not heap-profiled):
  - `tokenizers/tk-encode/src/tokenizer/pipeline/scratch_pool.rs`: `ScratchPool` keeps up to 256 `EncodeScratch` buffers and `put` returns them at whatever capacity they reached. #2917 bounded the *number* of buffers, not their *size*.
  - `tokenizers/tk-encode/src/models/bpe/merge_hot_cold_queue.rs`: `Entry` is six `u32` = 24 bytes and `cold` is `Vec<u64>`. For 6 Mi symbols that is about 144 + 48 = 192 MiB, which accounts for nearly all of the ~194 MiB growth.
- Likely design: trim oversized buffers on return to the pool above a high-water mark, keeping the word cache, as the reporter asks. Needs tokbench to show no slowdown, and the existing `tk-serialize/benches/scratch_scaling.rs` is relevant. A workload that repeatedly sends long inputs would realloc each time, so the policy needs care.
- Maintainer signal: none on this issue. For the closely related #2908, SBrandeis replied "Thanks for reporting! We'll fix it." and fixed it himself in two days.
- Scope: 2-4 days including tokbench runs.
- Risk: **high chance the maintainer fixes it first.** Re-check the issue right before starting. If he takes it, a useful alternative is a retained-memory regression test or measured data on trim thresholds.

## 5. Rejected candidates (do not re-investigate)

| Candidate | Why rejected |
|---|---|
| datasets #9191 quadratic `concatenate_datasets(axis=1)` | Assigned to author; PR #9192 open |
| datasets #9328 fingerprint peak RSS | PR #9329 open. It streams the pickle only; the protocol-5 zero-copy part is unsolved but changes every fingerprint, and the same author proposed it |
| datasets #9382 5 s sleep per shuffled Parquet pass | PR #9383 linked |
| datasets #5380 slow streaming `.skip()` | lhoestq agreed the approach Oct 13; cwklurks has PR #8792 open |
| datasets #2547 slow `load_from_disk` | Moved upstream to apache/arrow #55656 by behroozazarkhalili |
| datasets #8973 compression disabled in media structs | Assigned; PR #8975 open |
| datasets #9036 faster `to_sql` for SQLite | PR #9037 open; no maintainer reply |
| tokenizers #2725 BPE folds with affixes | PR #2803 "perf bpe support single-probe vocabulary folding with end-of-word affixes" (tysonnx) open since Dec 2 (title match; PR body not opened). Another commenter also asked to take it Nov 19 |
| tokenizers #2764 dense tables sized by max id | PR #2789 open |
| tokenizers #2818 piece-normalizer bytes | A contributor measured no gain with tokbench |
| tokenizers #2854 training tracker | Self-assigned by SBrandeis; many competing PRs |
| xet-core #1081, #853, #875, #964, #1110, #1018 | Reserved for the team (`holiday-backlog`). #964 also has PR #1143. #1081 overlaps closed draft #997 and open #1080 |
| pytorch #210131 math SDPA scaled key copy | Author's draft PR #210132 |
| pytorch #205998 gloo list all_to_all copies | Author has a patch; d4l3k told them to submit it after compiling and testing |
| pytorch #205855 gloo reduce_scatter = full allreduce | PR #205886 open, `ready for review`; #206123 closed |
| pytorch #207975 dynamo `itertools.product` | One volunteer in comments; another contributor has commits on a fork; #208590 listed on the page |
| pytorch #208974 guards built twice | PR #209993 open |
| pytorch #207845 strict export leak | PR #210405 linked |
| pytorch #204339 optimizer tensors kept alive | PR #205014 open |
| pytorch #154128 matmul memory >3 dims | PR #204673 open |
| pytorch #130614 Conv2d padding memory | Maintainer would accept a PR, but a collaborator offered in May 2026 and a second person asked Dec 20 |
| pytorch #159622 in-place ELU memory | Volunteer asked Oct 7, 2026; maintainer expects it not to be easy |
| mlflow #27044 `log_spans` re-reads whole trace | Bug, so MLflow team implements; assigned to reporter, who has a prototype and asked a maintainer to take over |
| mlflow #28909 indexed span attributes table | Not `ready`; author has a branch and wants assignment |
| mlflow #26059 `SearchLoggedModels` metrics | Assigned; PR #26060 open |
| kserve #6050 missing TCP_NODELAY | PR #6054 open |
| kserve #6193 inference logger tracker | All perf subtasks have PRs in review (#6148, #6180, #6173, #6190) |
| kserve #6533 client-only install extra | Volunteer waiting on a packaging decision from maintainers |

Complementary work that would not race anyone: independent measurement on issues that ask for it. ashtarkb offered this on mlflow #27044, and the datasets rules allow only a "concrete problem or code change" on other people's PRs, not "verified, works" comments.

## 6. Uncertainties and gaps
- WebFetch summaries can miss collapsed timeline items and can misstate labels or dates. Re-open each target issue before acting.
- Issue search coverage is partial: page 1-2 of 15 for datasets, 1 of 8 for mlflow, 1 of 4 for kubeflow/pipelines and BentoML, 1 of 3 and 1 of 7 for the pytorch listings.
- Repository activity was judged from PR/issue listings and PyPI, not commit pages, except xet-core and tokenizers (local clones).
- safetensors and huggingface_hub were only checked for contribution files. safetensors' PR template asks contributors to state AI model use, model version and, for model-written PRs, the prompts.
- No source build of pytorch, mlflow, kserve or BentoML was attempted. No test suites were run.
- 4.1: synthetic data; TensorFlow not measured; JAX rows few because it is so slow. 4.2: no heap profile and no tokbench run.
- Probe scripts: `/tmp/claude-0/s/710034618274/scratchpad/mlinfra_probe/` (`fmt_probe.py`, `rss/`). That directory is temporary.
- Side effect to note: I shallow-cloned `/home/user/upstream/huggingface__xet-core`.
