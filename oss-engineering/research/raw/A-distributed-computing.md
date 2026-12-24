# A - Distributed computing: Ray, KubeRay, Dask (researched 2026-12-24 UTC)

Labels: VERIFIED = fetched or run this session; INFERRED = my reasoning; UNVERIFIED = not established.
Most GitHub pages were read through WebFetch, which returns a model-written summary. Issue facts below are therefore paraphrases, and quotes from GitHub threads are short fragments as WebFetch gave them. Quotes from repository files were read raw. Open/closed state in list pages is sometimes inferred by the summarizer.

## Bottom line

- **No candidate passed every filter.** After opening about 40 issues, one (ray#63812) is unclaimed with no PR found, but maintainer interest is unproven. One (ray#63924) is a real, reproduced bug already covered by an open PR.
- **Ray is the best target for sustained work** in this domain, on review evidence. The cost is competition: most fresh Ray Data performance issues had a PR or a claimant within days.
- **Dask is a poor target now.** 471 open PRs, essentially one active merger, and a policy that closes AI-looking PRs unread.

## Part 1 - Repositories

### ray-project/ray - deep_dive
- **Status (VERIFIED):** active, default branch `master`. Local clone HEAD `ed36ccdf82`, 2026-12-24. Latest release 2.61.0, PyPI upload 2026-12-05 (https://pypi.org/project/ray/, https://github.com/ray-project/ray/releases).
- **Build:** Python, C++, Cython, Java. Ray Data and the autoscaler are pure Python and can be tested without compiling: install a wheel, then run `python/ray/setup-dev.py` (doc/source/ray-contribute/development.md). I installed `ray[data]==2.61.0` in a scratch venv without trouble. I did not run setup-dev.py or the test suite. A full Bazel C++ build on 4 vCPU / 15 GB was not attempted; expect it to be slow (INFERRED).
- **Rules (VERIFIED, raw files):** DCO sign-off on every commit (`git commit -s`), pre-commit, no CLA seen. CODEOWNERS are auto-requested; a committer adds the `go` label to run full CI. PRs go stale after 14 days without activity and close 14 days later (.github/workflows stale config); the `unstale` label or a milestone exempts them.
- **AI policy: restricts_autonomous, plus disclosure.** https://github.com/ray-project/ray/blob/master/AGENTS.md
  - "Pure code-agent PRs are **not allowed**. A human submitter must understand and defend the change end-to-end."
  - "The submitting human must review every changed line and run the relevant tests locally before requesting review."
  - PR descriptions must state why the work is not a duplicate, the test commands and results, and "That AI assistance was used."
  - "Do not open one-off PRs for trivial edits". "PRs that ignore this policy may be closed without review."
- **External review (VERIFIED, small sample):** 498 merged and 345 closed-unmerged PRs carry `data` + `community-contribution`. These are raw counts, not an acceptance rate; open PRs and superseded PRs are not separated out. 158 open PRs carry `data`.

| PR | Opened | First human response | Outcome |
|---|---|---|---|
| [#67664](https://github.com/ray-project/ray/pull/67664) vectorize ValueCounter | Nov 1 | Nov 18 | merged Dec 16; went stale once |
| [#67672](https://github.com/ray-project/ray/pull/67672) avoid whole-block copies | Nov 2 | Nov 2-3 (other contributors) | assigned reviewer approved Dec 1, merged Dec 14 |
| [#68790](https://github.com/ray-project/ray/pull/68790) remote args in fused Projects | Dec 3 | Dec 3 (contributor); formal approval Dec 12 | merged Dec 12 |
| [#69159](https://github.com/ray-project/ray/pull/69159) std() overflow | Dec 16 | Dec 17 | merged Dec 17; its predecessor #67891 had closed as stale |
| [#67807](https://github.com/ray-project/ray/pull/67807) autoscaler v2 scheduling | Nov 4 | Nov 6 (contributor); rueian Dec 10 | merged Dec 21 |
| [#67943](https://github.com/ray-project/ray/pull/67943) row-group pruning, derived predicates | Nov 7 | unclear | closed Dec 7, replaced by a team PR (#68916) with co-author credit |

  Sample: 6 PRs, hand-picked for performance relevance, not random. None is confirmed as a first-time contributor. For #67943 WebFetch reported no human review but also quoted "the design from the review here", so its review history is unresolved.
- **What gets accepted (INFERRED from the sample):** before/after numbers, a control case showing no regression, equivalence tests, and benchmarks rerun after rebase. rueian asked for a rerun against current master in #67807.
- **What fails:** staleness. 17 of the 25 most recent unmerged closures in this filter carried the `stale` label.
- **GSoC:** the sibling report `G-org-history.md` found no Ray org or accepted project for 2024-2026. I did not re-check.
- **Performance richness 5/5.** 84 open issues labelled `data`+`performance`, 100 labelled `core`+`performance`.

### ray-project/kuberay - maybe
- **Status (VERIFIED):** active, default `master`; v1.8.0 listed as latest, 26 Nov (https://github.com/ray-project/kuberay/releases). Go operator, Python clients, TypeScript dashboard.
- **Build:** Go build and envtest should fit this machine (INFERRED, not run). Scalability claims need many pods or a simulated cluster.
- **Rules:** small PRs, "subject: message" titles, design changes proposed as a PR in the repo. No CLA or DCO statement in the part of CONTRIBUTING.md I read.
- **AI policy: disclosure_required.** https://github.com/ray-project/kuberay/blob/master/CONTRIBUTING.md
  - "AI tools are welcome, but you are responsible for every line you submit."
  - "**Disclose it:** Answer the "AI assistance" section in the PR template".
  - "Do not use AI tools to write responses to review comments."
- **External review:** 1 PR sampled. [#5491](https://github.com/ray-project/kuberay/pull/5491): opened Nov 2, comment Nov 3, review Nov 14, merged Dec 15.
- **GSoC:** none found per `G-org-history.md`.
- **Performance richness 2/5.** The best lead, [#5636](https://github.com/ray-project/kuberay/issues/5636) (multi-host scaling, including an O(M*N) `WorkersToDelete` loop), has a volunteer since Dec 21 and is largely a design effort.

### dask/dask - maybe (watch, do not invest first)
- **Status (VERIFIED):** active, default `main`. Release 2026.11.0 on 2026-11-23 (PyPI).
- **Build:** pure Python with pixi; easy here (INFERRED, not run).
- **Rules:** tests plus `pixi run lint`; the docs prefer a linked issue already discussed by the community.
- **AI policy: restricts_autonomous, plus disclosure.** https://github.com/dask/dask/blob/main/docs/source/develop.rst
  - "Do not use tools to think or speak for you in discussions, code reviews, or any other interactions within the Dask community."
  - "The AI agent can exclusively open _draft_ PRs that are clearly tagged as being written by unsupervised AI."
  - "You must replace all AI-generated prose with your own human thoughts."
  - "**Maintainers will close, without reading it, any issue or PR that looks written by AI.** First draft written by AI is OK. Final PR is not."
- **Community:** 471 open PRs. On the first page of recent merges, 24 of 25 were by crusaderky and one by dependabot. External merges do happen: of 25 non-crusaderky, non-bot merges (May-Nov 2026 apart from one in April), most were docs or small fixes. [#12682](https://github.com/dask/dask/pull/12682), an import-time improvement, was opened Oct 26, then reviewed and merged Nov 17.
- **GSoC:** `G-org-history.md` found Dask absent from the 2025 and 2026 NumFOCUS ideas lists and no Dask project.
- **Performance richness 3/5.** Real graph-optimization problems, but no open issue uses a `performance` label.

### dask/distributed - maybe
- **Status (VERIFIED):** active, `main`, 2026.11.0 on 2026-11-23. Same policy text in AGENTS.md: "You must never think or speak instead of the user in discussions, code reviews, or any other interactions with other humans." It points to the shared Dask contribution guide.
- **Community:** external merges in November 2026 include #9391, #9393 and #9378. [#9355](https://github.com/dask/distributed/pull/9355) removed fjetter from CODEOWNERS (Aug 26), which suggests less maintainer capacity (INFERRED).
- **Performance richness 3/5.** 43 open `performance` issues. Of the 25 on page 1, only #9200 was opened in 2026; the rest date from 2018-2024.

### dask/dask-expr - skip
- **Merged into dask/dask (VERIFIED).** README: "The Implementation is now the default and only backend for Dask DataFrames and was moved to https://github.com/dask/dask. This repository is no longer maintained." The code lives in `dask/dataframe/dask_expr/`. The page showed no archive banner.

## Part 2 - Opportunities

### 1. ray#63812 - autoscaler v1 `get_nodes_for` is quadratic in pending demand
https://github.com/ray-project/ray/issues/63812
- **State:** open since Jun 3, 2026, no assignee, labels core/enhancement/performance. Last discussion Jun 4; label edit Oct 20.
- **Problem (VERIFIED in code):** `python/ray/autoscaler/_private/resource_demand_scheduler.py`. Each loop iteration adds one node, re-scores every node type over all remaining demands, then re-sorts and re-packs them in `get_bin_pack_residual`. The reporter measured 88.9 s for one call with 9,838 bundles.
- **Reproduced here.** `ray==2.61.0`; the function is identical to master HEAD. Two node types, uniform `{CPU: 8, memory: 1e9}` demands, two per node. Single runs, CPU time:

| Demands | Nodes chosen | Time |
|---|---|---|
| 500 | 250 | 0.09 s |
| 1,000 | 500 | 0.38 s |
| 2,000 | 1,000 | 1.84 s |
| 4,000 | 2,000 | 8.28 s |

- **Comparison:** the v2 scheduler on master launched 2,000 uniform nodes in 0.35 s. That workload differs (one node type, one demand per node), so this is not a like-for-like ratio.
- **Maintainer signal is lukewarm.** rueian noted this is autoscaler v1 and asked about v2 bottlenecks instead. The reporter runs v1 in production and asked whether the change is welcome; no answer is visible.
- **Is v1 still in use?** `enable_autoscaler_v2` defaults to `false` in `ray_config_def.h`, but `ray up` defaults to v2 (`commands.py`, `RAY_UP_enable_autoscaler_v2` = "1"). I did not establish KubeRay's default.
- **Competing work:** no PR found searching `63812`, `get_nodes_for`, `resource_demand_scheduler`, PRs by dentiny, and page 1 of 2 of open "autoscaler" PRs. GitHub search missed a known PR elsewhere (see #2), so repeat this. dentiny posted an inline diff and may want to submit it.
- **Shape of a PR:** batch identical demands when not strict-spread; test identical output on randomized inputs in `test_resource_demand_scheduler.py`; include a distinct-demand control.
- **Gate:** the human contributor should first ask on the issue whether v1 changes are accepted and whether dentiny plans a PR. Do not start before an answer.

### 2. ray#63924 (duplicate: #61485) - coordinator reservation loop. NOT AVAILABLE, complementary only
https://github.com/ray-project/ray/issues/63924
- **Blocker:** open PR [#61487](https://github.com/ray-project/ray/pull/61487) by weimingdiit (Mar 4, 2026), approved by contributor slfan1989, with maintainers pinged Mar 19 and Apr 16 and no maintainer review visible. Its bot summary says it already caches search positions and tracks bundles that cannot be placed. bveeramani put it in the "Data issue and PR backlog" milestone on Aug 19. edison-cc also offered a fix on Aug 21.
- **Problem (VERIFIED in code):** `_compute_reservations` in `default_autoscaling_coordinator.py`. Master now has a scan cursor, so bundles that fit are cheap. A bundle that fits nowhere still scans every node, once per bundle. The caller holds the coordinator lock and still carries `TODO(hchen): Optimize the following triple loop`.
- **Reproduced here** on functions extracted from master HEAD: 7 requesters, one bundle per node each, 64-CPU nodes, median of 3.

| Nodes | Bundles all fit | First requester fills the cluster |
|---|---|---|
| 200 | 2.2 ms | 75 ms |
| 800 | 9.5 ms | 1,352 ms |
| 1,600 | 18 ms | 5,407 ms |

- **Prototype:** remembering bundle shapes that already failed in the current request cut the saturated case from 1,326 to 5.1 ms (800 nodes) and 5,473 to 10.3 ms (1,600). Node assignments were identical on about 15,000 random PACK/SPREAD/STRICT_SPREAD cases (20,000 drawn, STRICT_PACK skipped). Capacity only falls within a request, so a failed shape cannot fit later.
- **Not shown:** effect on a running cluster, or the reporter's `GetTimeoutError` stall. bveeramani expected #62725 to fix the stall in 2.56; no confirmation is visible.
- **Complementary work:** offer these measurements and the exact-equivalence argument on #61487, which probably needs a rebase since the file has changed a lot. Open a PR only if its author or a maintainer says so.

## Rejected candidates (do not re-investigate)

| Issue | Why not |
|---|---|
| ray#69175 V2 slow on small files | Assigned to its author; rayo5o has a local fix for startup cost. Growth with file count (4,000 files packed in one read task) was suggested as separate work: watch for a split-out issue |
| ray#68850, #68710 scheduling-step latency | raramos9 owns both; PR #68754 open for #68710, awaiting maintainer direction on #68850 |
| ray#68527 driver caches grow | #68535 merged; #68829, #68907, #68988, #68996 open |
| ray#68665 zero-row bundles retained | PR #68666 in header |
| ray#65434 BlockOutputBuffer rebuilds | Claimed Oct 30; PR #68884 open |
| ray#65473 one-row fan-out overhead | Reporter has a fork draft; no maintainer reply |
| ray#67368 string_view growth | Draft #67742 |
| ray#68084, #66016 per-block stats retention | PR #66700 open |
| ray#67459 double batch copies | #67192, #67528 in flight |
| ray#67643 filter split at Project | PR #67656 in header |
| ray#67867 backpressure RPC | Fixed on master by #68848 |
| ray#67984 async UDF formatting | PR #67985 in header |
| ray#66147, #66145 Iceberg deletes / UPSERT | Author plans or has pushed fixes; Iceberg DSv2 is being rewritten by the team |
| ray#65544 read RSS 2-5x | nikitagrover19 investigating; one analysis blames `pre_buffer` and double-counted RSS |
| ray#65685 checkpoint restore | Team PRs in flight |
| ray#68401 write batching timeout | goutamvenkat-anyscale skeptical |
| ray#68404 Join schema cache | Assigned to 400Ping, confirmed Dec 4 |
| ray#43205 eager groupby validation | Assigned to omatthew98 since Apr 2024; assignment may be stale |
| ray#66718, #66959, #66775, #66525, #68067 (C++ core) | Author series, #66960, #66943, #66527, #68068 respectively |
| ray#65692, #65832, #68281 | Assigned or PR open |
| ray#52639 dashboard agent memory | Assigned since 2025; cause unconfirmed; takes hours to days to reproduce |
| ray#57624 v2 stalls at 1,000 workers | Assigned to rueian. Scheduler alone handled 1,000 nodes in 0.12 s on master (0.50 s in 2.61.0), so the pure scheduling part looks fixed; the end-to-end stall is untested |
| dask#9795 blockwise optimization is quadratic | novain-shibu offered a PR Oct 11 (32.2 s to 0.80 s claimed); no reply and no PR found |
| dask#12507 graph size depends on hash seed | PR #12509 open since Jul 19 |
| dask#12820, #12449 | Draft AI-tagged PRs #12821, #12593; no human review |
| dask#12318 delayed duplicates graph | Root cause is a deliberate design choice (#11881); needs a maintainer decision |
| dask#12885 free-threaded leak | Upstream CPython issue |
| distributed#9200 Xarray indices round trip | Confirmed by crusaderky, no PR seen; the fix is a cross-project protocol question with Xarray |

As instructed, ray#67565, #66999 and #66995 were not investigated.

## Limits
- ray `data`+`performance` was listed in full (84 issues, titles only for most). `core`+`performance` was seen for pages 1-2 of 4. Dask was covered by keyword searches, not exhaustively.
- "No PR found" rests on GitHub search and page headers. A search for `63924` returned nothing even though #61487 addresses the same loop, via its duplicate issue.
- Timings are single-machine microbenchmarks; other agents may have been using the CPU.
- Scripts are in `/tmp/claude-0/s/710034618274/scratchpad/` (`resv.py`, `fix.py`, `v1.py`, `v2.py`) and may be cleared. Running v2.py wrote bytecode caches into the shared Ray clone; I deleted the ones it created, and `git status` is clean.
