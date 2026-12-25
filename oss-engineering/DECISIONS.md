# Decisions

Dated record of engineering and process decisions, newest last. Each entry states what was decided, why, and what would change it.

## 2026-12-24

### D1. Orchestrator and worker models
- **Decision:** Orchestrator is Claude Fable 5.2 (`claude-fable-5-2`, confirmed from session metadata). Research, investigation, implementation and review workers are Claude Opus 5.6 at high reasoning effort, as requested.
- **Evidence:** A probe worker reported its system prompt line "You are powered by the model named Opus 5.6. The exact model ID is claude-opus-5-6."
- **Limits:** At most 8 agents run concurrently, so the 50 logical roles run in staged waves. No agent count or model is reported unless it actually ran.

### D2. What "GitHub access" means in this environment
- **Decision:** Treat all upstream interaction as read-only. Issues and PRs are read through a summarizing web fetcher (the GitHub JSON API returns 403 for upstream repositories); repository files are read from clones or `raw.githubusercontent.com`.
- **Consequence:** Anything load-bearing that came through the summarizer (ownership of an issue, a maintainer quote) is re-checked by a second independent agent and, where possible, against source code. Every public step is taken by the human contributor.

### D3. Workspace persistence
- **Decision:** Commit `oss-engineering/` to the private repository `GODOSTROYER/Oss` on the session branch `claude/wonderful-bardeen-w20uau` and push it there. Nothing is pushed to any upstream, fork or public repository.
- **Why:** The container is ephemeral; the mission requires that work survive across sessions. Announced to the owner before the first push.
- **Would change it:** Owner asks to stop pushing; then commits stay local.

### D4. Upstream clones live outside the workspace repository
- **Decision:** Clones go under `/home/user/upstream/`, `/home/user/apache/`, `/home/user/ray-project/`; only pinned commit IDs, patches and scripts are stored in the workspace (`repositories/`, `implementation/`, `investigations/`).
- **Why:** Keeps private research and upstream code separate in both directions.

### D5. DataFusion is research-only until the owner personally directs a specific task
- **Decision:** No implementation work targeting `apache/datafusion` (or `apache/datafusion-comet`, which adopts the same policy) under this programme.
- **Why:** DataFusion's policy (read first-hand at commit 3a99ec2): agents "without meaningful, task-specific human supervision" must stop, and "Broad goals such as 'get some PRs merged into production codebase' do not qualify, even if a human initiates or periodically reviews the work." This programme is such a broad goal.
- **Would change it:** The owner picks one concrete DataFusion task, studies it, and directs the work step by step.

### D6. GPU-dependent opportunities are researched but not pursued here
- **Decision:** vLLM, SGLang, TensorRT-LLM and similar GPU-bound performance work is excluded from implementation and penalized in ranking.
- **Why:** The verification machine has no GPU; unverifiable performance claims are not acceptable.

### D7. All six initial leads rejected as primary targets
- **Decision:** None of Ray #67565, #66999, #66995 or DataFusion #26937, #20942, #23978 is pursued as an authored contribution.
- **Why (verified 2026-12-24):** Ray #67565 is fixed at HEAD by merged PR #68916; the other five each have an owner with an open PR or a lapsed-but-unrejected implementation by the issue author. Racing them would violate both projects' duplicate-work rules. Complementary work (independent benchmarks, human review) remains possible. Details: `research/competing-work.md`.

### D8. Concentrate rather than spread
- **Decision:** Recommend one primary ecosystem, one complementary ecosystem, and at most a handful of carefully chosen PRs before the GSoC application window, instead of contributions across many repositories.
- **Why:** (a) GSoC 2027 eligibility requires a student or an "open source beginner"; the FAQ counts "a small number (<10) of issues or PRs across various packages" plus continued involvement in one project joined as GSoC preparation as beginner-level, and says "Regular contributors to an open source project are not beginners." (b) arrow-rs and DataFusion maintainers explicitly rank down accounts with PRs across many repositories in a short period (arrow-rs #11808) and close drive-by AI PRs.
- **Open question for the owner:** student status and existing public contribution history decide how tight this constraint is.
