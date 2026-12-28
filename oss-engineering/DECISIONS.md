# Decisions

Dated record of engineering and process decisions, newest last. Each entry states what was decided, why, and what would change it.

## 2026-12-24

### D1. Orchestrator and worker models
- **Decision:** The session's own model orchestrates. Research, investigation, implementation and review workers run on the model tier and reasoning effort the owner asked for in the mission brief. Exact model names are reported in the session chat and are deliberately not written into repository files.
- **Evidence:** A probe worker reported the model named in its own system prompt, and it matched the request.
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

### D9. Primary ecosystem: Apache Arrow Rust. Complementary: Apache Calcite. Long-term target: Arrow / DataFusion committer
- **Decision (2026-12-25):** Concentrate on `apache/arrow-rs` (including the parquet crate). Apache DataFusion is the natural extension inside the same community, for work the owner personally directs (D5). Apache Calcite is the complementary track, started with one Jira comment on CALCITE-7903 and nothing more until the Arrow work is in review.
- **Why:** Performance work is arrow-rs's daily business; the committer criteria are written down; recent committers got there through benchmarks, optimisation and heavy reviewing (`research/raw/B-governance.md`); maintainers are short of reviewers; and our own profiling found six unreported problems there, so the owner does not have to race for public issues. Calcite offers optimiser depth, clean ownership of CALCITE-7903 and a shortage of reviewers.
- **Would change it:** arrow-rs maintainers reject the first contribution as unwanted; the owner prefers JVM or Python work; a GSoC mentor appears in another project.

### D10. First contribution: arrow-rs `sort_to_indices` on sliced List / ListView arrays
- **Decision (2026-12-25):** Prepare, locally only, a fix for `sort_list` / `sort_list_view` ranking the parent's whole child array for every slice. Benchmark first, fix second, Dictionary variant kept out as a separate later change.
- **Why:** Highest-ranked policy-eligible opportunity (`research/ranked-opportunities.md`): found by our own profiling, no existing report or competing work found, same class of bug the maintainers fixed in RowConverter (#7996), cast (#11359), take (#11360) and concat (#11270), small and easy to review, deterministic evidence.
- **Constraints:** arrow-rs requires AI use to be disclosed and the author to understand every line; maintainers close pull requests they take for AI spam; people without write access may have three open non-draft pull requests. The owner reviews, reruns, rewrites the text in their own words and submits personally.

### D11. GSoC and the committer path may not coincide
- **Finding (2026-12-25, verified on the Arrow dev list):** Apache Arrow had no GSoC project in 2024-2026, and on 2026-02-24 an Arrow PMC member wrote that no Arrow subproject planned to take part that year (https://lists.apache.org/thread/722m8w7x8c8zxrxvd2o3mym840yc3v9z). DataFusion was its own GSoC organisation in 2025 only; its 2027 thread (#28223) had no volunteer administrator or mentor when read. The ASF umbrella had one 2027 idea listed on 2026-12-10.
- **Decision:** Keep Arrow Rust as the primary ecosystem because it serves the long-term goal whether or not GSoC happens. Treat a GSoC project there as possible only if an Arrow or DataFusion committer agrees to mentor; decide by early March 2027 (dates in `gsoc/preparation-roadmap.md`). The second proposal slot is a fallback that does not depend on Arrow; MariaDB is the writer's suggestion and the fact-checker judged it weaker than it looks, so it is **not** decided. The owner chooses after answering the eligibility questions.
- **Open questions for the owner:** student status; number of existing public issues and pull requests; earlier GSoC participation; country and age; weekly hours (the plans assume about 10).

### D12. Local commit attribution in upstream scratch clones
- **Decision:** Draft commits made by agents in `/home/user/upstream/arrow-rs-wt/*` are throw-away. The deliverable is plain diffs plus proposed commit messages in `implementation/` and `pull-requests/`; the owner creates the real commits under their own name and discloses AI assistance in the pull request, as arrow-rs asks. No agent attribution trailer is proposed for upstream commit messages unless the owner wants the ASF-recommended `Generated-by:` line.


### D13. Final form of the sort fix
- **Decision (2026-12-25):** Option A of the design (rank only the child range the rows use), as built by the first implementer, with three later changes: the list view range is read straight from the offsets and sizes of all rows that are not empty; names and `OffsetBuffer::first()` / `last()` follow the existing helpers; the test is shortened and two gaps in it are closed. The second implementation's `nullif` mask for list views is not included.
- **Why:** Smallest change that keeps the gain. Reading offsets and sizes directly costs about a third fewer extra instructions per row on unsliced list views than going through the list of valid rows (valgrind counts, `benchmarks/candidate/arrow-rs-sort-sliced.md`), and it is the rule `list_view_visible_values` (arrow-cast) and `compute_list_view_bounds` (arrow-row) already use. The mask adds a threshold and a special case for a situation nobody has reported.
- **Accepted costs:** null list view rows count toward the range; a list view that breaks the format in a null row now panics where it used to sort (review finding C1); empty-row handling is kept although the code would be shorter without it (finding T4), because one empty row at offset 0 would otherwise undo the gain for a slice.

### D14. Dictionary sort is a separate, later proposal and its prototype is not ready
- **Decision (2026-12-25):** Do not propose the dictionary prototype (`investigations/arrow-rs-sort-sliced/dict/`) as it is. If it is taken up after the list change is merged, start from the reviewer's masking version (`dict/review/mask.diff`) and choose the threshold from quiet-machine timings on presorted integers, Boolean values and very small arrays.
- **Why:** The independent review showed that compacting the dictionary copies values it does not need to and is slower than today's code for wide values; masking the unused values with `nullif` gives the same indices. A second agent confirmed that, but also showed that instruction counts overstate masking's advantage on presorted integers, so the threshold is still open (`dict/review/`, `reviews/arrow-rs-sort-sliced/dict.md`, `verify-dict.md`).

### D15. Public actions stay with the owner
- **Decision:** For arrow-rs the agent prepares drafts and evidence only. Opening the issue, pushing to a fork, opening the pull request and answering review are done by the owner from their own account, in their own words, after their own run of the tests and benchmarks.
- **Why:** The owner's standing rule requires explicit approval for every public action. arrow-rs requires that the author can debug and own the change and is upfront about AI use, and its maintainers close pull requests they take for unreviewed AI output. A pull request opened by an agent would fail both.

### D16. Version 4 is the final code; three further micro-optimisations were declined
- **Decision (2026-12-25):** The fix stays at version 4 (`e4a107be`): version 3 with rows indexed through plain slices (`value_offsets()`, `value_sizes()`) instead of the buffer wrappers. Not adopted: a `move` closure over a rank slice (review finding F1), skipping `slice()` when the range covers the child, and a vectorisable range pass in the native offset type.
- **Why:** Each declined change saves a few instructions per row or per call and costs an unusual form, a second code path, or generic integer code that neither precedent (`list_view_visible_values`, `compute_list_view_bounds`) uses. F1's saving disappears with one codegen unit (`reviews/arrow-rs-sort-sliced/round2/verify-overhead.md`). A maintainer can ask for any of them; the measurements are ready (`reviews/arrow-rs-sort-sliced/round2/overhead.md`).
- **Would change it:** a maintainer asks for one of them, or objects to the list view overhead.

### D17. How cost on unsliced input is measured and reported
- **Decision (2026-12-25):** The claim about cost where the change cannot help rests on instructions executed (valgrind) and bytes allocated, reported for Cargo's default profile (what `cargo bench` uses in arrow-rs) and for one codegen unit. Wall-clock timings of small inputs are reported with their ranges as context only. The timing harness rotates through 64 inputs for small cases and runs each case in its own process.
- **Why:** A first run showed a 4,096-row Boolean case twice as slow with the fix. The cause was not the fix: sorting one small input repeatedly is learned by the branch predictor, the benefit varies with code placement, and the slow mode also fell on the baseline (`investigations/arrow-rs-sort-sliced/predictor/README.md`). Per-row instruction counts also turned out to depend on the number of codegen units.
- **Limit:** No hardware counters on the test machine, so mispredictions were not counted directly, and the cause of the slowest mode was not identified.

## 2026-12-27

### D18. Keep preparation local and distinguish it from submission

GitHub reported [GODOSTROYER/Oss](https://github.com/GODOSTROYER/Oss) as public,
contrary to the original assumption in D3. The default branch had only the project title.
The work continued locally from [the last research checkpoint](https://github.com/GODOSTROYER/Oss/commit/89374c8f5d8026847206374b0a07a552d59bb110).
No issue, comment, branch push or pull request was made in this pass. D15 still applies.
Keep personal eligibility answers and any private notes outside the repository.

### D19. Keep measurements tied to their inputs

Use all ten original Criterion pairs, all eight original harness rounds and both instruction
profiles. Preserve the [canary evidence](benchmarks/raw-results/arrow-rs-sort-sliced/machine-steadiness/)
and report paired variation. File dates after checkout cannot establish when a run finished.
Keep the [new measurements](benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md) separate.
The newer Arrow snapshot has the same two source files but a different Rust version and
a changed `minify` kernel. The [verification record](reviews/arrow-rs-sort-sliced/round2/verification.md)
identifies the revisions, comparison results and test scope.

## 2026-12-28

### D20. Review List and LargeList first, keep ListView separate

**Recommendation for the owner.** Retain the exact [version 4 pair](implementation/arrow-rs-sort-sliced/)
from D16 for review history. Start a new checkout with the
[List and LargeList pair](implementation/arrow-rs-sort-sliced/list-only/) if proceeding.
This is a local recommendation. There has been no request or approval from a maintainer.

**Why revisit the scope.** Version 4 misses requirement 2 of the
[original design](investigations/arrow-rs-sort-sliced/DESIGN.md#what-must-hold).
Shuffling 2,048 empty rows among 2,048 singleton ListView rows slowed every one
of 20 paired sorts across the two builds. Simply changing the conditional did
little. A selection hint increased all-empty time by 67.5% relative to version 4.
Checking the ends first helped when the rows were ordered. With the rows rotated
and a limit of one, that experiment took 25.6% longer than upstream.
Combining a selection hint with full-child reuse reduced this cost. It still
slowed all ten pairs of a 4,096-row, all-empty view over two unused child values
(median +42.5%). Skipping the scan when child length was at most the row
count helped that two-value case. At 4,097 fully used values and 4,096 rows
the scan saved no ranking work. A limit of one took 15.9% longer for presorted
integers and 17.8% longer for Booleans at the median, with some faster pairs.
See the [controlled measurements](benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md).

**Why this implementation.** Ordinary List offsets are nondecreasing. Two offsets
suffice to locate the child span. Borrowing the full child when possible keeps
compact allocation totals unchanged. Capturing a borrowed slice of ranks in
the closure reduces work in the default build. The two changes considered under
D16 are confined to this smaller alternative. See the [measurements](benchmarks/candidate/arrow-rs-sort-sliced-list-only.md)
and [verification](reviews/arrow-rs-sort-sliced/round2/list-only.md). The cost with
one codegen unit can still reach 2.63% more instructions on presorted singletons.

**Reconsider ListView** if a design preserves the gain on slices and addresses
ordered and out-of-order mixed views, empty children, very small inputs and
positive limits, or if a maintainer accepts a documented trade-off. D14 and D15
still apply. No upstream submission is implied.
