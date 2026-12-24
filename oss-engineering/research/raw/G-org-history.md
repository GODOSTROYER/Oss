# G. GSoC organisation history, 2024-2026, for data / database / ML-infra ecosystems

Researched 2026-12-24 (UTC). Read-only.

**Labels.** VERIFIED = fetched this session, URL given. INFERRED = my reasoning from verified facts. UNVERIFIED = not confirmed.
**Historical participation is not a guarantee for 2027.** 2027 organisations are announced 2027-02-18; nobody is confirmed today.

## 1. What matters most

1. **Eligibility has to be settled first.** Google's FAQ (last updated 2026-12-03) requires "Student or Open source beginner" and says "Regular contributors to an open source project are not beginners." If the beneficiary is **not** a student, building a long public track record could remove eligibility. Details in section 3.
2. **Apache is the broadest route, and there is a close precedent.** "Improving Iceberg Read Performance" passed in GSoC 2026 under the Apache Software Foundation (ASF). It began as the contributor's own idea.
3. **DataFusion was its own org in 2025 only. It did not apply in 2026** because nobody volunteered to run it. A 2027 thread is open (#28223, 2026-12-10), with no volunteer administrator visible.
4. **MariaDB and PostgreSQL are the steadiest database orgs** (own org in all three years). MariaDB's accepted 2026 projects lean more towards engine performance.
5. **Most of the named companies' projects are absent.** DuckDB, Polars, ClickHouse, Ray, vLLM, SGLang, llama.cpp, Hugging Face, PyTorch, MLflow, Prefect, Dagster, BentoML, Delta Lake, Grafana, Dask and others were neither orgs nor the home of an accepted project in 2024-2026.
6. **AI-written proposals are a serious risk.** Google's FAQ: "Do not Use AI to write your proposal, it's very obvious when you do and many mentors will reject it immediately."

## 2. Method and limits

- The official archive JSON works over plain `curl`, which avoids the summariser:
  - orgs: `https://summerofcode.withgoogle.com/api/archive/programs/{2024,2025,2026}/organizations/`
  - projects: `https://summerofcode.withgoogle.com/api/archive/programs/{year}/projects/`
  - ideas and guidance links: `https://summerofcode.withgoogle.com/api/program/{year}/organizations/`
- Full lists, not samples: 195 / 185 / 184 orgs and 1127 / 1191 / 1096 projects for 2024 / 2025 / 2026.
- **The project archive contains only projects with status "passed"** (all 3,414 records). Failed or withdrawn projects are missing, so counts below are "passed", not "accepted". Example: PostgreSQL's wiki says Google approved 7 in 2026; the archive shows 6.
- Absence was tested by keyword over org names and descriptions, and over project titles, abstracts and tags.
- Ideas lists that never became projects are only covered where I opened the list (ASF JIRA, CNCF, NumFOCUS, PostgreSQL, MariaDB, Kubeflow, CERN-HSF, DataFusion 2025).

## 3. GSoC 2027: dates and eligibility

**Dates (VERIFIED, https://summerofcode.withgoogle.com/api/program/2027/):**

| Milestone | Date |
|---|---|
| Org applications | 2027-01-18 to 2027-02-02 |
| Orgs announced publicly | 2027-02-18 |
| Contributor proposals | 2027-03-15 to 2027-03-30, 18:00 UTC |
| Accepted projects announced | 2027-04-29 |
| Coding starts | 2027-05-24 |

**Eligibility (VERIFIED, verbatim, https://developers.google.com/open-source/gsoc/faq):**

- "Student or Open source beginner"; "Accepted into GSoC no more than once previously"; 18+; not resident in a U.S.-embargoed country.
- A beginner is "Someone with minimal open source experience." It is still fine if the experience only includes, among others:
  - "Opening a small number (<10) of issues or pull requests against various open source packages."
  - "Continued involvement in an open source project that you joined as part of GSoC preparation."
- "Regular contributors to an open source project are not beginners."
- "GSoC is not for experienced open source developers."
- Professional engineers: "While open to various backgrounds, GSoC targets newcomers. Professionals often find the required time commitment difficult to balance."
- Exceptions: "No. Requirements are strictly enforced to ensure fairness."
- Up to two proposals may be submitted, one accepted (from the WebFetch reading of the same page).

**What this means (INFERRED):**

- If the beneficiary is an enrolled student, the beginner test does not apply on the wording ("Student **or** ...").
- If not, concentrate on one project joined as GSoC preparation. Spreading 10 or more PRs over many projects is the riskier pattern.
- The orchestrator needs three facts from the user: student status, prior GSoC participation, and existing OSS history. I could not read the 2027 Program Rules text; confirm against it.

## 4. Participation matrix

Numbers are passed projects. "-" means not an org that year, or no project found.

### Apache projects

ASF was an org in all three years: **20 / 25 / 34** passed projects (2024 / 2025 / 2026).

| Project | 2024 | 2025 | 2026 | Evidence |
|---|---|---|---|---|
| DataFusion | - | **own org**, 2 | - (did not apply) | Discussion #20033 |
| Arrow | - | - | - | No ASF project or ticket. Arrow appears only as a dependency elsewhere (e.g. CERN-HSF PODIO) |
| Iceberg | - | 1 via Beam (Beam YAML/Kafka/Iceberg) | **1, own idea** | GSOC-335 |
| Spark | - | - | idea only | SPARK-55163; no accepted project |
| Flink | - | - | - (related: 1 Fluss) | GSOC-331 is Fluss. A Flink connector idea belonged to IoTDB (GSOC-308) |
| Beam | 2 | 4 | 3 | Most regular of the listed Apache data projects |
| Airflow | - | - | 1 | GSOC-329, agent skills, not performance |
| Calcite, Druid, Pinot | - | - | - | No ticket labelled gsoc2024-2026, no project |
| OpenDAL | 3 | - | - | GSOC-255, 256, 257, 272 |

Other ASF data projects that did take part:
- **2024:** SkyWalking BanyanDB (incl. query-subsystem optimisation), RocketMQ lock optimisation, HugeGraph memory management.
- **2025:** BanyanDB object storage, RocketMQ POP optimisation, Kvrocks controller UI. Doris filed ideas in 2024 and 2025 but no Doris project appears in the archive.
- **2026:** AsterixDB dynamic memory management, Fluss RoaringBitmap, Wayang (JDBC driver; data-lake engines), IoTDB, HugeGraph query engine, Cassandra CEP-59.

### Others

| Ecosystem | 2024 | 2025 | 2026 | Notes |
|---|---|---|---|---|
| MariaDB | 4 | 6 | 8 | own org |
| PostgreSQL | 5 | 7 | 6 | own org; acts as umbrella for pgmoneta, pgagroal, pgexporter, pgwatch |
| Kubeflow | 8 | 11 | 8 | own org, not under CNCF. KServe appears only as "Kserve Models Web App" (2025) and as a component |
| CNCF | 11 | 11 | 5 | umbrella; breakdown below |
| Prometheus | 2 via CNCF | - | - | created timestamps; gogo/protobuf removal |
| Prometheus-Operator | 3 | 2 | - | own org; states it "hasn't been selected" for 2026 |
| NumFOCUS | 35 | 31 | 26 | umbrella. **Dask not on the 2025 or 2026 ideas list** and no Dask project in any year |
| CERN-HSF | 17 | 25 | 25 | umbrella |
| UC OSPO | 16 | 15 | 15 | umbrella for University of California research systems |
| OpenVINO | 8 | 14 | 17 | own org; includes CPU inference work |
| Ceph | 3 | 5 | 3 | own org |
| SQLancer | - | 4 | - | own org, DBMS testing |
| Metaflow | - | - | 2 | own org, new in 2026 |
| JBoss Community | - | - | 8 | 5 of 8 are Debezium (CDC) |
| EROFS filesystem | - | - | 3 | own org, new in 2026 |
| STE\|\|AR / HPX | 4 | 6 | 4 | own org, C++ parallel runtime |

**No org and no accepted project found, 2024-2026:** DuckDB, Polars, ClickHouse, Delta Lake, Ray, KubeRay, Prefect, Dagster, vLLM, SGLang, llama.cpp/ggml, Hugging Face, PyTorch, MLflow, BentoML, Kueue, Karpenter, Kubernetes autoscaler, OpenTelemetry, Grafana/Loki/Tempo, Envoy, containerd, Cilium, GreptimeDB, Databend, OpenSearch, QuestDB, TiKV.
- Several appear only as a dependency or tool in someone else's project (e.g. OpenStreetMap's "DuckDB Backend for Martin TileServer").
- "PyTorch" matches are model ports or PyTorch-Ignite (NumFOCUS).
- NumFOCUS 2024's ideas list was not opened.
- **Percona** applied for 2026 and was turned down: "Google was unable to accept Percona this year" (https://forums.percona.com/t/google-summer-of-code-2026-project-ideas/40141).

### CNCF: which subprojects

VERIFIED from https://github.com/cncf/mentoring/tree/main/programs/summerofcode and the archive.

| Year | Projects with ideas | Passed projects came from |
|---|---|---|
| 2024 | GOSST collaboration, Falco, in-toto, Jaeger, Keptn, Knative, KubeArmor, Gateway API, LitmusChaos, Meshery, Prometheus, Service Mesh Performance, WasmEdge, Open Cluster Management | KubeArmor (2), Prometheus (2), GOSST, Falco, WasmEdge, Knative, Gateway API, Open Cluster Management, Service Mesh Performance |
| 2025 | etcd, Harbor, Jaeger, KCL, Knative, Konveyor, KubeArmor, Kubebuilder, KubeStellar, Kubewarden, Lima, LitmusChaos, Meshery, Open Cluster Management, ORAS, TUF, Vitess, WasmEdge | Kubewarden, KubeStellar, Vitess, **etcd (caching library)**, Knative, Kubebuilder, Lima, Open Cluster Management, Meshery, Jaeger, WasmEdge |
| 2026 | Drasi, Inspektor Gadget, Jaeger, kgateway, KitOps, Kmesh, kpt, ModelPack, OpenKruise, OSCAL Compass, PipeCD, WasmEdge | OpenKruise, **kgateway (benchmarking)**, kpt, OSCAL Compass, Drasi |

Among passed projects, the only Kubernetes SIG-level work found was Gateway API (2024) and Kubebuilder (2025). Kueue, Karpenter and autoscaler had none.

## 5. How Apache registers GSoC ideas

VERIFIED: https://community.apache.org/gsoc/ , .../gsoc/guide-to-being-a-mentor.html , .../gsoc/use-the-comdev-gsoc-issue-tracker-for-gsoc-tasks.html , .../gsoc/mentee-ranking-process.html

1. ASF applies once as an umbrella. "Any ASF member and experienced committers can submit ideas via Jira."
2. Projects on ASF Jira label their own issue `gsocYYYY` and `mentor`. Projects on GitHub Issues file a ticket in the **GSOC** Jira project with `gsocYYYY`, `mentor` and the project name.
3. Admins turn labelled tickets into a wiki list, e.g. https://cwiki.apache.org/confluence/display/COMDEV/GSoC+2026+Ideas+list
4. Outside ideas are allowed, but "these ideas have to be vetted on the project dev list."
5. Unscored proposals are rejected; proposals with no mentor by the ASF's internal review date are "down-rated".

**Tickets carrying each label** (counts from the Jira REST search `labels=gsocYYYY`):

| Label | Tickets |
|---|---|
| gsoc2024 | 34 |
| gsoc2025 | 45 |
| gsoc2026 | 78 |
| gsoc2027 | 1 (GSOC-336, Maven 4 dependency tracking; already names an expected assignee) |

The 2027 ideas wiki page exists and currently lists only that Maven idea: https://cwiki.apache.org/confluence/display/COMDEV/GSoC+2027+Ideas+list

**How ASF scores proposals (0-19 from the mentor):** skills 0-4; proposal quality 0-4; interview 0-3; originality 0-2 ("2 if proposal is original idea from student"); worked with the community on public lists 0-2; time commitment 0-2; responsiveness 0-2. It also says "we much prefer new mentees to repeat mentees" and lists external commitments such as a job as a warning sign. That page still refers to Melange (a retired system), so parts may be dated.

**Spark caution.** SPARK-55163 (client-side metadata caching for Spark Connect) was labelled gsoc2026, but a July 2026 comment says it is "blocked by -1 binding vote". Not available as it stands.

## 6. Best-fitting organisations

Order reflects fit for query-engine, storage and memory work that can be benchmarked on 4 vCPU / 15 GB / no GPU.

### 6.1 Apache Software Foundation, especially Iceberg

- **Ideas:** https://s.apache.org/gsoc2026ideas (2026); 2027 page above.
- **Precedent:** "Improving Iceberg Read Performance", mentor Russell Spitzer. Final report: https://github.com/varun-lakhyani/gsoc-apache-iceberg/blob/main/README.md
  - Before the proposal: five earlier PRs, then issue #15287, a proof-of-concept PR #15341 (2026-02-16) and a community-sync talk (2026-03-17).
  - A dev-list idea vetting and vote is linked. The Jira ticket GSOC-335 is dated 2026-03-31, the contributor deadline.
  - The proof of concept was closed as stale. The merged work was smaller and different: benchmarks (#16219, #16593), `EagerInputFile` (#16729) and the Parquet read-path integration (#17284).
  - The contributor reports 39-43% lower compaction runtime versus default on AWS with S3. Not reproduced here.
- **Other performance titles:** "Dynamic Memory Management for Apache AsterixDB" (Shiva Jahangiri), "Native RoaringBitmap Integration for Apache Fluss" (Jark Wu), "Optimizing Apache RocketMQ's POP Consumption Process" (2025), "Cloud Storage Integration for BanyanDB" (2025).
- **Requirements:** template on the ASF page. "One of our evaluation criteria is that you have already engaged with the community".
- **Channels:** the project's dev list, dev@community.apache.org, Jira.
- **AI policy:** no GSoC-specific one found. Iceberg: contributors should "understand the core ideas behind the implementation end-to-end"; its AGENTS.md says "Never auto-generate replies to review comments" and asks for a `Generated-by: <tool>` token in commits.

### 6.2 Apache DataFusion (conditional)

- **2025 (own org, 2 passed):** "Improving Spilling Execution in DataFusion" (Yongting You) and "Supporting Correlated Subqueries in Apache DataFusion" (Jay Zhan, Andrew Lamb).
- **2025 ideas:** https://datafusion.apache.org/contributor-guide/gsoc/gsoc_project_ideas_2025.html . Included high-performance aggregations, continuous performance monitoring, binary size and interval analysis.
- **2026:** no application. timsaucer (2026-01-27) asked for "a champion who will spearhead the project"; alamb had no bandwidth; closed 2026-02-04 without a volunteer (https://github.com/apache/datafusion/discussions/20033).
- **2027:** https://github.com/apache/datafusion/issues/28223 opened 2026-12-10 by contributor mohitgurav20.
  - It asks whether to apply alone or through ASF, and proposes cardinality-estimation gaps (#25610) and a memory-drift harness (#25650, #23393).
  - Member 2010YOUY01 is neutral. They expect many AI-generated applications and prefer contributors with lasting reasons to take part.
  - No administrator or mentor had volunteered in the four comments I read. **Those two ideas are effectively that contributor's; do not take them over.**
- **Requirements (2025):** introduce yourself on the list or Discord; a small PR was optional. Template: https://datafusion.apache.org/contributor-guide/gsoc/gsoc_application_guidelines_2025.html
- **AI policy (current, repository-wide):** "We welcome AI-assisted PRs, but **do not accept contributions from fully autonomous agents** or unreviewed 'AI dumps'". It also rejects broad goals such as "get some PRs merged into production codebase".
- **Possible route (INFERRED):** a committer could file a GSOC Jira ticket under the ASF umbrella, removing the need for a separate org application. It still needs a willing mentor.

### 6.3 MariaDB

- **Ideas:** https://mariadb.com/docs/general-resources/community/contributing-participating/google-summers-of-code/google-summer-of-code-2026
- **2026 titles:** "Parallel HNSW Index Construction for MariaDB Vector Search" and "One-pass HNSW search" (Sergei Golubchik, Alessandro Vetere); "Streaming window functions and optimization of RRF queries" (Dave Gosselin, Oleg Smirnov); "Optimize INFORMATION_SCHEMA Queries" (Jan Lindström).
- **2025:** "Reduce computations in JOINs by using Bloom-filter-based pre-joins".
- **Requirements:** "To improve your chances of being accepted, it is a good idea to submit a pull request with a bug fix to the server." No template found on that page.
- **Channels:** Zulip https://mariadb.zulipchat.com/ and the developers mailing list. Tasks are MDEV tickets.
- **AI policy (https://mariadb.org/?p=40507):** "MariaDB Server welcomes AI-assisted contributions." Disclosure is by commit trailer, and "A contribution the submitter cannot explain will not be accepted." No GSoC-specific rule found.
- **Hardware:** single-node C++, benchmarkable here (INFERRED).

### 6.4 PostgreSQL

- **Ideas:** https://wiki.postgresql.org/wiki/GSoC_2026 ; guidance https://wiki.postgresql.org/wiki/GSoC . No 2027 page yet (404).
- **2026 funnel (its wiki):** 193 submissions, 14 projects submitted, 11 approved internally, 7 approved by Google.
- **Core-engine work:** "B-tree Index Bloat Reduction (Page Merge)" passed. Mentors in the archive: Pavlo, Kirk Wolak, Andreas Karlsson.
- **Listed for 2026, no matching passed project:** "Monitoring Tools Performance: pg_stat_statements and LWLock Contention" (Kirk Wolak, Nik Samokhvalov, Andrei Lepikhov). Whether it returns in 2027 is UNVERIFIED.
- **Mix:** 5 of 6 passed 2026 projects are ecosystem tools, mostly pgmoneta.
- **Requirements:** own ideas must be discussed "before the organization application happens which means in January - at the latest." Around 4 pages. Drafts go to the mentors list, not Slack.
- **Channels:** gsoc-mentors@lists.postgresql.org, Slack #gsoc-contributors. Do not contact admins on LinkedIn.
- **AI policy:** none seen on the two wiki pages.

### 6.5 CERN-HSF

- **Ideas:** https://hepsoftwarefoundation.org/gsoc/2026/summary.html
- **2026 titles:** "S3 Backend for RNTuple" (Giacomo Parolini), "Apache Arrow Interface for PODIO" (Wouter Deconinck, Dmitry Kalinkin), "Characterizing I/O Performance for ML Data Loaders at Scale using Darshan" (Rui Wang), "Automated Software Performance Monitoring for the ATLAS experiment" (Maciej Szymański).
- **Requirements:** a private evaluation test from the mentor comes before proposal help; email mentors with a CV. In 2026 it asked for **no contact before 19 February or after 16 March**.
- **AI policy:** none found on the activities page.

### 6.6 CNCF

- **2027 page is live but had no ideas when read:** https://github.com/cncf/mentoring/blob/main/programs/summerofcode/2027.md . Recommended proposal date for projects is 2027-01-13; two mentors are required per idea.
- **Performance titles:** "Benchmarking and Performance Evaluation of Inference Routing Extensions in kgateway" (2026, Daneyon Hansen); "Generic High-Performance Caching Library for etcd" (2025, Serathius, Madhav Jivrajani); "Automating Benchmarking of KubeStellar Data-Plane" (2025).
- **Channels:** https://github.com/cncf/mentoring/discussions , soc@cncf.io.
- **AI policy:** links the Linux Foundation generative AI guidance; each project's own rules also apply.
- Passed projects fell from 11 to 5 in 2026.

### 6.7 Kubeflow

- **Ideas:** https://www.kubeflow.org/events/upcoming-events/gsoc-2026/ . No 2027 page (404) and no "GSoC 2027" result in kubeflow/community.
- **Closest titles:** "Kubeflow SDK/SparkClient - Batch Jobs, Observability & Production Readiness" and "OptimizationJob CRD for Hyperparameter Optimization" (2026); "Support Volcano Scheduler in Kubeflow Trainer" (2025). Mentors include Andrey Velichkevich, Shekhar Rajak and Tariq Hasan.
- **Requirements:** proposal template; own ideas accepted; use the public Slack channel #kubeflow-contributors, not private messages.
- **AI policy (https://www.kubeflow.org/docs/about/ai_policy/):** "If you can't explain it, don't submit it." Substantial AI use must be disclosed.
- Mostly platform and control-plane work, less pure performance.

### 6.8 OpenVINO

- **Ideas and rules:** https://github.com/openvinotoolkit/openvino/wiki/Google-Summer-Of-Code
- **2026 titles:** "GGUF Reader V2 in OpenVINO GenAI", "Optimizing Quantized Model Inference on ARM", "OpenVINO Profiling using VTune & GTPin", "AVX2-Accelerated Collision Detection". Some need ARM or Intel GPU hardware we lack.
- **Requirements:** a prerequisite PR is **mandatory**, with no more than two PRs open at once. A template is provided.
- **AI policy (strict):** "Purely AI-generated applications are not allowed and will result in disqualification." "AI must not be the primary problem-solving or code-generating mechanism."

### Worth a look

- **Rust Project** (13 passed in 2026): "LLMs must not be used for communicating with us", and proposals must be written by the applicant (https://github.com/rust-lang/google-summer-of-code/blob/main/gsoc/README.md).
- **LLVM** (11): the 2026 thread says "GSoC proposals generated using Large Language Models (LLMs) will not be accepted" (quote via WebFetch; raw text not cross-checked).
- **EROFS, QEMU, GCC, HPX:** systems-performance projects such as "Multi-Threaded Decompression Support in fsck.erofs" and "Fast Snapshot Load for QEMU".
- **NumFOCUS:** scores applicants with points, including 5 for a PR on existing code. "At the organization level, contributors must clearly cite any AI tools used."
- **UC OSPO:** its 2027 page is live (https://ucsc-ospo.github.io/osre27/) and still recruiting mentors.

For non-GSoC contributions, DuckDB's CONTRIBUTING.md says: "Please do not submit pull requests generated by AI (LLMs)."

## 7. Suggested use of this research (INFERRED)

1. Confirm student status, prior GSoC participation and OSS history before committing to any plan.
2. Primary track: one Apache data project where contribution, benchmark and mentor relationship build together. Iceberg has the strongest precedent; DataFusion is a good technical fit but uncertain for 2027.
3. Hedge: MariaDB, which had the most passed query-engine and index projects in 2026 of the orgs reviewed.
4. PostgreSQL is time-critical if proposing an original idea: January 2027.
5. The user should write proposals and all mentor messages personally.
6. Recheck on 2027-02-18, when accepted orgs are published.

## 8. Not verified

- Whether any org will take part or be accepted in 2027.
- The full 2027 Program Rules text.
- Whether AI policies exist for PostgreSQL GSoC, CERN-HSF, or MariaDB GSoC beyond the pages opened.
- Failed or withdrawn projects, and submission counts outside PostgreSQL.
- Whether absent companies ever applied and were rejected (only Percona and Prometheus-Operator were found saying so).
- Performance figures reported by contributors.
