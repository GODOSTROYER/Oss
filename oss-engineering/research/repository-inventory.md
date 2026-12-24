# Repository inventory

Screened 2026-12-24 (UTC) by 11 domain research agents (Claude Opus 5.6); synthesized by the orchestrator. **83 repository entries** (81 distinct repositories; two were screened independently by two agents and both verdicts are shown).

How to read this: every row is what an agent **fetched that day** (repository files via raw.githubusercontent.com, GitHub pages through a summarizing fetcher). Nothing here was built or benchmarked in this pass. "Build here" is an inferred rating for the 4 vCPU / 15 GB / no-GPU verification machine. Full evidence, URLs and quotes are in `research/raw/A-*.md`.

AI-policy classes: **prohibits_ai** (do not submit AI-generated work), **restricts_autonomous** (AI assistance allowed only with real human direction, review and accountability; agents may not act on the repo), **disclosure_required**, **permissive**, **none_found**.


## Apache query engines

| Repository | Status (as fetched) | Build here | AI policy | Perf richness (1-5) | Verdict | Why |
|---|---|---|---|---|---|---|
| `apache/arrow-rs` | Active, main branch; arrow 60.2.0 released 2026-11-21 (main at 60.3.0), roughly monthly releases; 240 open PRs | easy | disclosure_required | 5 | **deep_dive** | Best fit: CPU-only microbenchmarks, clear acceptance bar, reviewers actively merge outside performance work. Competition for listed issues is fierce. |
| `apache/calcite` | Active, main branch; 1.42.0 released 2026-05-31; 1.43 ready but had no release manager as of the late-2026 state-of-project mail | easy | none_found | 3 | **deep_dive** | Narrow but strong: planner-performance bugs are JVM-only, reproducible here, and less contested than Rust repos. Hosts the best single candidate. |
| `apache/datafusion` | Active, main branch; 56.0.0 released 2026-11-24 (main at 57.0.0-dev) | moderate | restricts_autonomous | 5 | **maybe** | Richest performance work, but only if the engineer personally owns one task end to end. Not a target for agent-driven contribution. |
| `apache/datafusion-comet` | Active, main branch; docs cite 1.2.0 benchmarks; latest release date not found | hard | restricts_autonomous | 4 | **maybe** | 92 open performance issues, but heavy build, cluster-scale evidence and quick claiming make it a poor first target. |
| `apache/arrow` | Active, main branch; 27.0.0 on PyPI 2026-12-21 | moderate | disclosure_required | 4 | **maybe** | Good C++ kernel work, but slower review and no strong unclaimed performance issue found this pass. |
| `apache/datafusion-ballista` | Active, main branch; 56.0.0 released 2026-11-29; 154 open issues | moderate | none_found | 2 | **skip** | Performance issues are cluster-scale and the maintainer typically files and fixes them himself. |

**Domain takeaway (agent).** apache/arrow-rs is the best sustained-engagement target: CPU-only work, explicit benchmark-evidence rules, and outside performance PRs merging constantly, some within 2-7 days with AI use disclosed. The best single open problem is CALCITE-7903 (~170x slower join planning): unassigned, no PR found, reproducer attached. Biggest caveat: DataFusion (and Comet, by adoption) bars autonomous agents and says broad goals like "get some PRs merged" do not qualify, which is close to this orchestrated effort. Treat both as human-led only, with no agent posting. Fresh issues are usually claimed within hours, so finding problems by profiling will beat picking from issue lists.


## Apache big-data platforms

| Repository | Status (as fetched) | Build here | AI policy | Perf richness (1-5) | Verdict | Why |
|---|---|---|---|---|---|---|
| `apache/pinot` | active, default branch master; latest 1.6.1 (11 Dec 2026), 1.6.0 (23 Oct 2026) | moderate | permissive | 5 | **deep_dive** | Current, well-specified maintainer perf issues, fast review, single-JVM benchmarks. Main risk is that core maintainers do the same work quickly. |
| `apache/druid` | active, default branch master; latest 39.0.0 (02 Dec 2026), 38.0.0 (01 Oct 2026) | moderate | none_found | 5 | **deep_dive** | Perf PRs merge quickly and existing JMH benchmarks fit our machine. Many open perf issues are old or already claimed. |
| `apache/spark` | active, default branch master; latest 4.3.0 (30 Oct 2026), 4.2.1 (27 Oct 2026), 3.5.10 (22 Nov 2026) | moderate | disclosure_required | 5 | **maybe** | Very rich in planner and codegen work, but reviews of outsiders look slower and regular contributors take most tickets. |
| `apache/flink` | active, default branch master; newest tag release-2.4.0, docs list 2.4 as stable (release date not fetched) | moderate | disclosure_required | 4 | **maybe** | Good serialization and codegen work, but nothing proceeds until a committer assigns the ticket. |
| `apache/beam` | active, default branch master; latest 2.79.0 (16 Dec 2026), 2.78.0 (02 Nov 2026) | moderate | restricts_autonomous | 2 | **skip** | Current perf candidates are taken, the performance label is mostly 2022-2023 issues, and the AI policy fits this kind of effort poorly. |

**Domain takeaway (agent).** apache/pinot is the best sustained target: outside PRs I sampled were reviewed within days, maintainers split performance issues into PR-sized parts, and pinot-perf gives single-JVM JMH reproduction. Druid is a close second, with an official perf PR type and merges within days. The biggest caveat is competition: Pinot's core developers, gortiz especially, do much of the perf work themselves, so ask on the issue before coding. Attribution also needs care, because Pinot, Flink and Beam each reject or reserve Co-authored-by trailers for AI tools. Nothing was built or benchmarked in this pass, so all numbers come from the cited issues.


## Table formats, storage, serialization

| Repository | Status (as fetched) | Build here | AI policy | Perf richness (1-5) | Verdict | Why |
|---|---|---|---|---|---|---|
| `delta-io/delta-kernel-rs` | active; v0.32.0 (2026-12-16, from changelog); adjacent repo, not on the assigned list | easy | restricts_autonomous | 5 | **deep_dive** | Collaborator-filed, scoped, unassigned memory/CPU issues that can be checked on CPU only. Caveat: maintainers have closed micro-optimizations without clear benefit. |
| `apache/iceberg-rust` | active; v0.11.0 (Nov 3; year inferred 2026) | moderate | restricts_autonomous | 5 | **deep_dive** | Best visibility and perf appears on the roadmap, but very crowded: hot issues often get a PR within a day. |
| `apache/parquet-java` | active; 1.18.2 (Nov 11 2026), 1.19.0-rc11 (Dec 23 2026) | moderate | none_found | 4 | **maybe** | Rich encode/decode hot paths but short of reviewers. Independent benchmarking and review of stalled perf PRs is the best way in. |
| `delta-io/delta-rs` | active; rust-v1.1.5 (Nov 27), python-v1.7.0 (Nov 22) | moderate | restricts_autonomous | 4 | **maybe** | Real perf work exists, but every good candidate examined was claimed or lacked a reproduction. |
| `apache/iceberg` | active; 1.12.0 (Sep 30; year inferred 2026) | moderate | restricts_autonomous | 3 | **maybe** | Only repo here with a verified GSoC 2026 idea, but the perf issues examined had authors already working on them. |
| `apache/iceberg-python` | active; 0.12.0 (Sep 1; year inferred 2026) | easy | restricts_autonomous | 3 | **maybe** | Fast external merges, but perf work is moving to iceberg-rust through pyiceberg-core and is owned by mbutrovich. |
| `apache/iceberg-go` | active; latest release not checked; adjacent repo | easy | none_found | 3 | **maybe** | Clear claim process and a high-impact commit-retry issue (#2899), but its reporter offered to implement it. |
| `delta-io/delta` | active; 4.5.0 (Dec 12; year inferred 2026) | hard | none_found | 2 | **skip** | Heavy Spark build, and the one strong perf issue (#7459) has a willing author with a larger redesign planned. |
| `apache/opendal` | active; v0.60.0 (Dec 8; year inferred 2026) | moderate | disclosure_required | 2 | **skip** | No concrete perf issue among 46 matches; work is mostly services and bindings. |
| `apache/parquet-format` | active; last commits Dec 14 2026 | easy | none_found | 1 | **skip** | Specification only; no perf code to improve. |

**Domain takeaway (agent).** delta-io/delta-kernel-rs is the best sustained target: collaborators file scoped, unassigned memory and CPU issues, dhat and criterion tooling exists, and the few external PRs sampled merged within days. Its biggest caveat is a high bar for allocation work (\"don't optimize, just don't pessimize\"), plus no known GSoC route. apache/iceberg-rust offers more visibility and the ASF GSoC umbrella, but has 188 open PRs and hot issues are claimed quickly. Its #3589 looks available again after stale-bot closures, if the reporter agrees. No upstream code was built or benchmarked.


## Analytical engines and dataframes

| Repository | Status (as fetched) | Build here | AI policy | Perf richness (1-5) | Verdict | Why |
|---|---|---|---|---|---|---|
| `vortex-data/vortex` | Active, default branch develop; 0.99.0 released 23 Dec 2026, roughly weekly releases | easy | disclosure_required | 5 | **deep_dive** | Rich CPU, memory and IO work, benchmark-first process, AI allowed, quick builds. Risk is the very fast core team. |
| `pola-rs/polars` | Active, main; Python Polars 2.2.0 released 24 Nov 2026 | moderate | restricts_autonomous | 5 | **deep_dive** | Holds the best single opportunity (#25707), but engage narrowly: accepted issues only, with a human doing all interaction. Core team does most performance work. |
| `ClickHouse/ClickHouse` | Extremely active, master; v26.12.6.9-stable released 24 Dec 2026 | hard | permissive | 5 | **maybe** | Welcomes outside performance work, but issues often arrive with patches or same-day PRs, and iteration on this machine would be slow. |
| `lance-format/lance` | Active, main; v17.0.0-beta.5 pre-release 24 Dec 2026; latest stable not found | moderate | none_found | 5 | **maybe** | Very receptive, but every performance issue I opened already had someone working on it. |
| `Eventual-Inc/Daft` | Not archived; v0.7.26 (06 Oct) latest, v0.8.0-rc.1 (04 Nov); newest commit shown on main is 9 Nov 2026 | moderate | disclosure_required | 4 | **maybe** | Suitable work exists, but the six-week commit gap and unanswered questions make it a risky long-term bet. |
| `duckdb/duckdb` | Active, main; v2.0.1 released 20 Nov 2026 | moderate | prohibits_ai | 5 | **skip** | Rules out AI-generated PRs. Only viable if the engineer writes the code personally. |
| `databendlabs/databend` | Default branch main; activity and releases not checked | hard | disclosure_required | 4 | **skip** | The real-S3 verification requirement does not fit our local setup. |

**Domain takeaway (agent).** vortex-data/vortex is the best sustained target: it builds quickly here, asks for benchmarks before changes, allows AI with disclosure, and merges outside performance PRs. The best single opportunity is Polars #25707, an accepted, unassigned issue; I reproduced it and found a likely root cause that is not mentioned on the issue. Biggest caveat: Vortex has 349 open PRs and a small, very fast core team that may fix any open issue first or close PRs it finds too large. Polars forbids agents from interacting with its repository, so a human must do every post and PR, disclose AI use, and stick to accepted issues. DuckDB asks people not to submit AI-generated PRs, and none of these engines was its own GSoC org in 2024-2026.


## Distributed computing

| Repository | Status (as fetched) | Build here | AI policy | Perf richness (1-5) | Verdict | Why |
|---|---|---|---|---|---|---|
| `ray-project/ray` | active, default branch master (HEAD ed36ccdf82, 2026-12-24); latest release 2.61.0, PyPI 2026-12-05 | moderate | restricts_autonomous | 5 | **deep_dive** | External performance PRs with benchmarks do get reviewed and merged, and Python parts are testable here. Main cost is heavy competition: most fresh performance issues already have a PR or claimant. |
| `ray-project/kuberay` | active, default branch master; v1.8.0 marked latest, released 26 Nov | moderate | disclosure_required | 2 | **maybe** | Healthy review, but little CPU-verifiable performance work. Best lead (#5636, multi-host scaling) has a volunteer and is mostly design. |
| `dask/dask` | active, default branch main; release 2026.11.0, PyPI 2026-11-23 | easy | restricts_autonomous | 3 | **maybe** | Real quadratic graph-optimization problems, but one active merger, a flooded queue, and most good leads already have a PR or a volunteer. |
| `dask/distributed` | active, default branch main; release 2026.11.0, PyPI 2026-11-23 | easy | restricts_autonomous | 3 | **maybe** | 43 open performance issues, but on page 1 only one was opened in 2026. Slightly better external merge record than dask/dask. |
| `dask/dask-expr` | merged-into dask/dask (dask/dataframe/dask_expr/); README says no longer maintained; no archive banner seen | easy | unknown | 1 | **skip** | README: "This repository is no longer maintained." |

**Domain takeaway (agent).** Ray is the best sustained-engagement target here: benchmarked external performance PRs do get reviewed and merged, and Ray Data and the autoscaler can be tested in pure Python on this machine. No candidate passed every filter: #63812 is unclaimed but maintainer interest is unproven, and #63924 is reproduced but already covered by open PR #61487. The biggest caveat is competition, since most fresh Ray Data performance issues already had a PR or claimant, so credibility will come from reviewing, reproducing and benchmarking others' PRs before authoring. Dask is a weak target for now: 471 open PRs, one dominant merger, and a policy of closing AI-looking PRs unread. Neither Ray nor Dask shows GSoC participation in the sibling report, so GSoC 2027 needs a different organization.


## Workflow orchestration

| Repository | Status (as fetched) | Build here | AI policy | Perf richness (1-5) | Verdict | Why |
|---|---|---|---|---|---|---|
| `apache/airflow` | Active, branch main, last commit 2026-12-24. Latest core release 3.4.1 (14 Dec 2026). | moderate | disclosure_required | 5 | **deep_dive** | Richest performance surface of the three, clear AI rules, and several proven optimizations stale-closed with the defect still on main. Review latency is the main cost. |
| `dagster-io/dagster` | Active, branch master, last commit 2026-12-23. Release 1.13.35 / 0.29.35 (18 Dec 2026). | easy | none_found | 4 | **maybe** | Holds the best single opening found, with maintainer support for the direction. Fresh performance issues are claimed within days and review of core storage changes is uneven. |
| `PrefectHQ/prefect` | Active, branch main, last commit 2026-12-23. Latest stable release 3.9.9 (22 Dec 2026). | easy | permissive | 3 | **maybe** | Fast review and the best in-repo benchmark setup, but few unclaimed, current performance issues that reproduce on one machine. |

**Domain takeaway (agent).** apache/airflow is the best sustained target: very active, deep CPU and DB performance work, a clear AI-disclosure policy, and parallel work explicitly allowed. The best single opening is in Dagster: cron freshness policies re-run up to 1000 cron ticks of validation on every deserialization (33-82 ms measured here for slow-path crons), a maintainer has already objected to this, and the earlier PR went stale. The biggest caveat is competition and scarce review: new performance issues usually get a PR within days, and Airflow auto-closes PRs after 45 idle days plus 5. Several good performance PRs died that way without a maintainer rejecting them, so stale-closed PRs with the defect still on main are the better source of work. Contact the original authors before reviving any of them.


## AI inference systems

| Repository | Status (as fetched) | Build here | AI policy | Perf richness (1-5) | Verdict | Why |
|---|---|---|---|---|---|---|
| `huggingface/tokenizers` | Active; HEAD b54f646 on 2026-12-24; latest tag v1.0.1 (release PR closed 2026-12-24) | easy | restricts_autonomous | 5 | **deep_dive** | CPU-only, fast builds, clear perf bar, outside perf PRs merged, new v1 engine with real memory and truncation gaps. |
| `safetensors/safetensors` | Moved from huggingface/safetensors; active (merges Dec 2026); highest tag seen v0.8.0 | easy | disclosure_required | 3 | **maybe** | Good fit technically, but two insiders are actively restructuring the I/O code and outside perf PRs wait. |
| `ggml-org/llama.cpp` | Very active; branch master; highest semver tag seen v1.2.0 | moderate | restricts_autonomous | 4 | **maybe** | Rich CPU work, but the good items found are claimed and kernel gains need many CPUs to validate. |
| `vllm-project/vllm` | Extremely active; highest tag seen v0.36.0rc2 | hard | restricts_autonomous | 3 | **maybe** | CPU-side work exists (Rust frontend, KV manager) but is claimed within hours and most perf issues need GPUs. |
| `triton-inference-server/server` | Active; README names release 2.76.0 (26.12 container); runtime code is in triton-inference-server/core | hard | none_found | 4 | **maybe** | Real CPU scheduler and storage work and outsiders get merged, but slow review, CLA and a heavy build. |
| `triton-lang/triton` | Active; highest tag seen v3.9.0; unrelated to Triton Inference Server | hard | none_found | 1 | **skip** | It is a GPU kernel language and compiler; performance is not verifiable on our machine. |
| `sgl-project/sglang` | Active; highest tag seen v1.0.1 | hard | none_found | 2 | **skip** | GPU-bound performance work, gated CI, very noisy tracker. |
| `NVIDIA/TensorRT-LLM` | Active; highest tag seen v1.4.0rc8 | infeasible | none_found | 1 | **skip** | Cannot be built or measured without NVIDIA hardware. |

**Domain takeaway (agent).** huggingface/tokenizers is the best sustained target: CPU-only Rust, a freshly rewritten v1 engine, an explicit benchmark bar (tokbench), and two outside perf PRs reviewed within about a day. I reproduced its memory-retention issue #2927 here and located the likely causes in code. Biggest caveat: maintainer SBrandeis fixes things himself very fast (#2908 took two days), and several outside perf PRs sit unreviewed, so comment before coding. None of the assigned projects appears in the GSoC 2025 or 2026 organization lists, so pair this with a GSoC-eligible org. vLLM, SGLang and TensorRT-LLM perf work is mostly GPU-bound or already claimed.


## ML infrastructure

| Repository | Status (as fetched) | Build here | AI policy | Perf richness (1-5) | Verdict | Why |
|---|---|---|---|---|---|---|
| `huggingface/tokenizers` | Active, default branch main; v1.0.1 on PyPI 2026-12-24. Adjacent repo added by me. | easy | permissive | 5 | **deep_dive** | Performance is the product, everything is CPU-verifiable, and outside perf PRs get real review. Risk: the maintainer often fixes reports himself within days. |
| `huggingface/datasets` | Active, default branch main; 5.2.0 released 2026-11-09 | easy | permissive | 4 | **deep_dive** | Good fit for data-engineering skills and trivially benchmarkable, but the queue is crowded and maintainers prefer writing most changes themselves. |
| `huggingface/xet-core` | Active, main; last commit seen 2026-12-21; hf-xet 1.8.2 on PyPI 2026-12-08. Adjacent repo added by me. | easy | permissive | 4 | **maybe** | Excellent CPU-verifiable issues, but the attractive ones carry holiday-backlog, reserved for the maintainers' team until end of 2026. Re-check January 2027. |
| `pytorch/pytorch` | Active, main; torch 2.16.0 on PyPI 2026-12-17 | hard | restricts_autonomous | 4 | **maybe** | The actionable label is the clearest maintainer signal seen, but every CPU-relevant actionable perf issue I opened already had a PR or volunteer. |
| `huggingface/transformers` | Active, main; 5.27.1 released 2026-12-11 | easy | permissive | 2 | **skip** | Only 7 contributions-welcome issues, none CPU data-path perf. A misstep here risks an organisation-wide block that would hurt datasets and tokenizers work. |
| `mlflow/mlflow` | Active, master; 3.19.0 released 2026-12-21 | easy | permissive | 4 | **skip** | Real tracking-store query problems exist, but policy reserves bug fixes for the team, and no ready, unassigned perf feature request was found. |
| `kubeflow/kubeflow` | Not archived, but a gateway repo; code lives in kubeflow/pipelines, trainer, katib, spark-operator, sdk and others | infeasible | disclosure_required | 1 | **skip** | Landing page only. Relevant for GSoC through its subprojects, not for performance work. |
| `kubeflow/pipelines` | Active, master; kfp 2.18.3 on PyPI 2026-12-02. Adjacent repo. | moderate | disclosure_required | 2 | **maybe** | Only worthwhile for GSoC positioning; no ready performance issue was found on the one page checked. |
| `kserve/kserve` | Active, master; 0.21.0 on PyPI 2026-09-25 | moderate | none_found | 2 | **skip** | Perf issues all have waiting PRs, review of outside fixes is slow, and the focus is LLM control-plane features. |
| `bentoml/BentoML` | Not archived, but quiet; 1.4.40 released 2026-10-23; newest merged PR seen Nov 17 | easy | none_found | 2 | **skip** | BentoCloud was removed from the docs in October and merges have slowed, suggesting reduced maintenance (inferred). Poor base for a multi-month record. |

**Domain takeaway (agent).** huggingface/tokenizers (added by me, not assigned) is the best sustained-engagement target: Rust, CPU-only, performance is the product, numbers from tokbench are mandatory, and an outside perf PR (#2882) went from opening to merge in 5 days. huggingface/datasets is second and has the most concrete near-term opening, but its maintainers say they prefer implementing most changes themselves. Biggest caveat: this domain is crowded. Of about 25 further perf issues I examined, nearly all had an open PR, assignee, volunteer or team reservation, and mlflow reserves bug fixes for its own team. Only two candidates survived; I reproduced both locally, but both are 1-2 days old and could be taken quickly. The best engineering repos here have no GSoC record; only Kubeflow does.


## CNCF / Kubernetes platform

| Repository | Status (as fetched) | Build here | AI policy | Perf richness (1-5) | Verdict | Why |
|---|---|---|---|---|---|---|
| `kubernetes-sigs/karpenter` | active; v1.16.0 (2026-12-24); default branch main | easy | restricts_autonomous | 5 | **deep_dive** | Accepted, unclaimed perf issue, CPU-only verification, and evidence that external perf PRs do merge. OWNERS approval can be slow. |
| `kubernetes-sigs/cluster-autoscaler` | active; main; PRs merged 2026-12-23; no releases shown (adjacent repo I added) | easy | restricts_autonomous | 5 | **deep_dive** | Approver-accepted perf problem with real profiles and merged benchmarks. Several active contributors overlap, so coordinate first. |
| `kubernetes-sigs/kueue` | active; v0.21.2 (2026-12-17); main | easy | restricts_autonomous | 5 | **maybe** | Very welcoming and rich in perf work, but every perf issue I read was claimed, parked or unproven. Good for building membership through smaller work. |
| `kubernetes/autoscaler` | active; master; HEAD commit 2026-12-23; VPA is the relevant part here | easy | restricts_autonomous | 3 | **maybe** | Easy to verify, one help-wanted memory bug. But the maintainer closed perf umbrella #10777 on Dec 8, saying VPA "isn't ready for this type of change". |
| `kubernetes/kubernetes` | active; v1.38.0 (2026-12-16); master | moderate | restricts_autonomous | 5 | **maybe** | Highest prestige, but extremely crowded and slow for newcomers. Two apparently open perf issues were already fixed. |
| `containerd/containerd` | active; v2.4.4 (2026-12-22); main | moderate | restricts_autonomous | 3 | **maybe** | One real CPU issue is open, but only 6 open kind/performance issues and no current maintainer signal on it. |
| `cilium/cilium` | active; v1.20.6 (2026-12-17); main | hard | restricts_autonomous | 2 | **skip** | Strictest AI policy here, and most of the 19 open perf issues are eBPF, IPsec or WireGuard work that cannot be verified on this machine. |
| `envoyproxy/envoy` | active; v1.40.2 (2026-10-27); main | hard | disclosure_required | 4 | **skip** | Rich perf backlog (48 open area/perf), but slow local builds make a sustained benchmark-driven record impractical here. |

**Domain takeaway (agent).** Best sustained target is kubernetes-sigs/karpenter: in-tree CPU-only benchmarks, a sampled first-time contributor's perf PR merged in 19 days, and an accepted, unclaimed perf issue (#3744). kubernetes-sigs/cluster-autoscaler is a close, adjacent second. The biggest caveat is crowding plus AI rules: attractive perf issues attract several PRs within days, and Kubernetes policy requires AI disclosure, bans AI commit trailers and AI-generated commit messages, and expects human-led review replies. Karpenter's AGENTS.md also forbids agents from creating issues, PRs or comments. None of the assigned repos had its own entry in the CNCF GSoC 2025 or 2026 idea lists, and the 2027 list is still empty, so this domain builds reputation more surely than a GSoC slot.


## Observability

| Repository | Status (as fetched) | Build here | AI policy | Perf richness (1-5) | Verdict | Why |
|---|---|---|---|---|---|---|
| `prometheus/prometheus` | active; v3.17.0 released 2026-12-10; main at a9f5f406 on 2026-12-24 | easy | restricts_autonomous | 5 | **deep_dive** | Best benchmark culture and written perf rules, but crowded: perfloop[bot] alone opened 32 PRs. Compete on design and evidence, not allocation shaving. |
| `grafana/loki` | active; v3.7.11 marked Latest (27 Nov), v4.0.0-rc.7 on 14 Dec (page omits year) | moderate | none_found | 4 | **maybe** | Real memory regressions exist, but both good ones found already have open PRs. Perf work is mostly done by staff. |
| `grafana/tempo` | active; v3.1.2 on 10 Dec (page omits year) | moderate | restricts_autonomous | 3 | **maybe** | Only 20 open issues matched performance terms; the one strong candidate (cubic parser) is nearly fixed. |
| `open-telemetry/opentelemetry-collector` | active, PRs merged December 2026; core release page not fetched | easy | restricts_autonomous | 3 | **maybe** | CodSpeed is in CI and pdata work is verifiable, but the best issue (#15895) is untriaged with two volunteers waiting. |
| `open-telemetry/opentelemetry-collector-contrib` | active; v1.6.0 / v0.167.0 on 10 Dec (page omits year) | easy | restricts_autonomous | 4 | **maybe** | Many components with quadratic or redundant work, but claims come fast. Best route is profiling a component and filing original findings. |
| `VictoriaMetrics/VictoriaMetrics` | active; v1.159.0 on 2026-12-21 | easy | permissive | 4 | **maybe** | Rich perf codebase, but staff own the perf issues sampled and the bar includes production evidence we lack. |
| `thanos-io/thanos` | active; v0.42.5 on 27 Oct (page omits year) | moderate | disclosure_required | 3 | **maybe** | Real memory problems, but triage looks thin and the best issue (#9103) has a reporter offering the PR. |
| `grafana/mimir` | active, issues dated December 2026; release page not fetched | moderate | none_found | 3 | **skip** | First page of issues showed little unclaimed, single-machine perf work. Shared TSDB and PromQL gains are better made in Prometheus. |
| `quickwit-oss/quickwit` | active, merges on 2026-12-24; v0.9.3 on 22 Oct (page omits year) | moderate | permissive | 4 | **maybe** | Many area:performance issues, some maintainer-written, in Rust and storage. Fewer rivals than Prometheus, but slow human review. |

**Domain takeaway (agent).** Prometheus is the best sustained target: written performance-PR rules, steady merged [PERF] work, a workable AI policy, and benchmarks that ran here. The biggest caveat is crowding: 734 open PRs, 32 PRs from an AI agent, and most attractive issues already have a PR; one external PR waited about five months for first review. No opportunity is clean on every criterion, so each needs a human comment on the issue before coding. Quickwit is the best secondary option, especially for Rust and storage. Prometheus had no section in the CNCF GSoC 2025 or 2026 idea files and 2027 has no ideas yet, so do not assume a slot.


## Emerging / smaller projects

| Repository | Status (as fetched) | Build here | AI policy | Perf richness (1-5) | Verdict | Why |
|---|---|---|---|---|---|---|
| `zarr-developers/zarr-python` | active; main; 3.5.0 (release notes merged 2026-12-23) | easy | restricts_autonomous | 4 | **deep_dive** | Responsive maintainer, CI benchmarks, CPU-only, and a reproduced unclaimed regression. |
| `apache/datafusion-ballista` | active; main; 56.0.0 (20 Dec) | moderate | none_found | 4 | **deep_dive** | Precise maintainer-written perf issues, unclaimed, in a new pipelined exchange with little benchmark coverage. |
| `apache/fluss` | active; main; 1.0.0 (22 Sep); fluss-rust still has its own repo, with Rust work also in apache/fluss | moderate | disclosure_required | 4 | **deep_dive** | Best GSoC precedent in this set, with real perf work, but many items are quickly taken by insiders. |
| `datafusion-contrib/datafusion-distributed` | active; commit 2026-12-24; donation to Apache DataFusion under discussion (#784, vote thread posted Nov 12) | moderate | none_found | 4 | **maybe** | Strong technical depth, but one lead maintainer moves fast and governance is unsettled. |
| `apache/paimon-rust` | active; main; v0.5.0 (13 Nov), Go binding v0.6.0-rc2 (22 Dec) | moderate | restricts_autonomous | 4 | **maybe** | Excellent perf review culture, but no well-scoped unclaimed perf issue today. |
| `quickwit-oss/tantivy` | active; main; 0.27.0 (2026-10-17) | easy | none_found | 5 | **maybe** | Richest perf surface, but issues are claimed almost at once and format changes stay with the core team. |
| `slatedb/slatedb` | active; main; merges on 2026-12-23 | moderate | disclosure_required | 5 | **maybe** | Great technical fit, but you must earn a vouch through well-researched issues before any PR. |
| `fjall-rs/lsm-tree` | slow; last main commit 2026-11-21; V4 rewrite open as WIP | easy | none_found | 4 | **maybe** | Excellent CPU-only problems, but essentially one maintainer with little review bandwidth during V4. |
| `apache/fory` | active; main; latest release not checked | moderate | restricts_autonomous | 3 | **maybe** | Current open issues are mostly cross-language correctness, and the AI process is heavy. |
| `valkey-io/valkey` | active; unstable branch; issues updated 2026-12-24 | easy | permissive | 4 | **maybe** | Friendly rules, but the perf issues seen need many-core hosts or already have a reporter's branch. |
| `lakehq/sail` | active; main; many merges 2026-12-24 | moderate | none_found | 3 | **skip** | Core-team velocity leaves little ownership headroom; the best perf issue already has promised PRs. |
| `feldera/feldera` | active; main; latest release not checked | hard | restricts_autonomous | 3 | **skip** | Policy explicitly favours existing users, and the RFC gate makes newcomer perf work slow. |

**Domain takeaway (agent).** zarr-python is the best sustained target here: it is CPU-only, runs CodSpeed in CI, merges outsiders' perf PRs, has clear AI rules, and has an unclaimed regression I reproduced on this machine (#4293). Ballista is the best Rust/distributed option, with two precise, unclaimed maintainer-written issues (#2674, #2672). Fluss has the best GSoC precedent, per the sibling report (not re-verified by me). Biggest caveat: good perf issues in these repos often get PRs within days, and Zarr is not on NumFOCUS's 2026 GSoC list. Re-check availability and ask on the issue before starting anything.


## Totals

- Verdicts: {'deep_dive': 19, 'maybe': 43, 'skip': 21}
- AI-policy classes: {'disclosure_required': 17, 'none_found': 22, 'restricts_autonomous': 31, 'permissive': 11, 'prohibits_ai': 1, 'unknown': 1}

## Name and status corrections found during validation

- `dask/dask-expr` has been merged into `dask/dask` (`dask/dataframe/dask_expr/`).
- `huggingface/safetensors` moved to `safetensors/safetensors`.
- `triton-lang/triton` is the GPU kernel language, unrelated to the Triton **Inference Server** (`triton-inference-server/server`, `.../core`).
- `kubeflow/kubeflow` is a gateway repository; code lives in component repositories such as `kubeflow/pipelines`.
- Cluster Autoscaler work is split between `kubernetes/autoscaler` and `kubernetes-sigs/cluster-autoscaler` (as observed by the agent; re-verify before acting).
- Lance lives at `lance-format/lance`.
