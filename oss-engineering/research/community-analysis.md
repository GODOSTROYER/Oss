# Community analysis

First-wave signals collected 2026-12-24 (UTC). These are **small samples read through a summarizing fetcher**, not statistics: no medians or acceptance probabilities are claimed anywhere in this workspace. Governance and committer-ladder findings are in the second part (added after the governance research completes).

## External-contributor signals per repository

| Repository | What a sample of external PRs showed | GSoC note |
|---|---|---|
| `apache/arrow-rs` | 25 latest merged performance PRs: 23 by non-members. Three opened: #12713 merged in 2 days, #12740 in 7 (both disclosed AI), #12529 in 15. #11808 and #11366 show high-volume AI accounts being deprioritized or closed. | Not separately listed in GSoC; any participation under the ASF umbrella was not checked. |
| `apache/calcite` | 25 latest merges come from a handful of authors, almost all correctness. Perf example #5448: reviewed same day, asked for measurements, merged in 5 days. #5344 (TopDownRuleDriver): opened Oct 19, merged Dec 11. | ASF umbrella participated 2023-2026; whether Calcite had projects was not checked. |
| `apache/datafusion` | 254 merged performance PRs; the latest 25 are dominated by regulars. alamb requested changes on #27446 for treating a symptom without a root-cause profile. Fresh perf issues usually had a PR or claim within hours. | Own organization in GSoC 2025, absent in 2026. 2027 undecided: issue #28223 has no mentor or application commitment. Org applications run Jan 18 - Feb 2, 2027. |
| `apache/datafusion-comet` | 25 recent merged performance PRs came from only 8 authors, mostly regulars. All perf issues I opened had a taker in the comments. | DataFusion subproject; no separate participation verified. |
| `apache/arrow` | One outside perf PR opened: #55444 waited a month for first human review, was independently re-measured by reviewers, then merged within a week. | ASF umbrella participated 2023-2026; Arrow projects under it were not checked. |
| `apache/datafusion-ballista` | 25 recent merges came from 10 authors including dependabot; andygrove most frequent. Several outside contributors do land fixes. | DataFusion subproject; no separate participation verified. |
| `apache/pinot` | 3 hand-picked outside PRs, all merged: #20641 reviewed and merged in 2 days, #20366 reviewed same day and merged in 18 days, perf PR #19915 approved in 5 days and merged in 37 after benchmark requests. | No Pinot entry found under ASF JIRA labels gsoc2024, gsoc2025 or gsoc2026. |
| `apache/druid` | 3 hand-picked PRs: #21120 merged in 2 days, perf PR #21134 merged in 2 days, #21127 closed as a duplicate of gianm's merged #21076. | No Druid entry found under the ASF GSOC JIRA labels for 2024 to 2026. |
| `apache/spark` | 2 hand-picked outside perf PRs, both still open: #59841 first human review after about 2 weeks, #59159 after about 5 weeks. Merged PRs display as Closed. | SPARK-55163 (Spark Connect metadata caching) carries label gsoc2026; acceptance not verified. |
| `apache/flink` | 2 open perf PRs seen: #30198 is a resubmission after the stale bot closed the first at 120 days; #30428 (AI disclosed) got a review in 3 days. 491 PRs open. | No Flink-owned idea found for 2024 to 2026; one IoTDB idea covers a Flink connector. |
| `apache/beam` | External PRs were not sampled. The issue tracker shows outside contributors claiming issues with .take-issue. | Strongest of the five: ASF ideas labelled gsoc2025 (GSOC-277, 278, 279, 294) and gsoc2026 (GSOC-273, 305, 311, 315). Accepted projects not checked. |
| `delta-io/delta-kernel-rs` | 3 PRs opened in detail: #3366 merged in 3 days, #4578 in 6 days (author appears Databricks-affiliated), #3493 merged Oct 12. Most listed authors are Collaborators. | No GSoC route found (one web search). |
| `apache/iceberg-rust` | One page of merged perf PRs (25 of 56) had many Contributor-badge authors. #3454 merged in 9 days. 188 open PRs; reviewers say review cycles are scarce. | Under the ASF umbrella; the 2026 list had one Iceberg idea, about Spark (Java), not Rust. |
| `apache/parquet-java` | Perf epic #3530: #3565, #3569, #3571 merged; #3566 and #3568 auto-closed stale with no reviews; #3567 open and stale. | No Parquet idea in the part of the ASF 2026 list read (200k of 267k characters). |
| `delta-io/delta-rs` | One listing page (25 of 402 perf PRs): fvaleye and ion-elgreco dominate; external #5242 merged Dec 21. | No GSoC participation found (one web search). |
| `apache/iceberg` | 15 merged PRs from a perf-style search: mostly regular contributors, 4 dependabot. Review timing not sampled. | ASF GSoC 2026 list had one Iceberg idea: "Making Spark readers asynchronous when opening files". |
| `apache/iceberg-python` | 20 recently updated merged PRs: 15 by Contributor-badge authors, 5 by one Member. Welcoming, mostly not perf work. | ASF umbrella; no Python-specific 2026 idea seen. |
| `apache/iceberg-go` | Not sampled. | ASF umbrella; no Go idea seen in the part read. |
| `delta-io/delta` | Not sampled in depth. | No GSoC participation found (one web search). |
| `apache/opendal` | Recent merges mostly dependabot, Xuanwo and chitralverma, with several external merges on Dec 24. Timing not sampled. | No OpenDAL idea in the part of the 2026 list read. |
| `apache/parquet-format` | Not sampled. | No Parquet idea in the part of the 2026 list read. |
| `vortex-data/vortex` | 25 recently closed PRs outside the presumed core team: 16 merged, 9 closed; some authors may be regulars. PR #13216 got human review in 2 days. #13379 was closed as too large. | Not an org in the 2024-2026 GSoC lists; umbrella participation unverified |
| `pola-rs/polars` | 110 merged vs 278 closed-unmerged first-contribution PRs. Two sampled merged PRs (#29396, #30785) were reviewed in 1-2 days, one with AI use disclosed. | Not an org in the 2024-2026 GSoC lists |
| `ClickHouse/ClickHouse` | 150 merged PRs labelled both external and pr-performance. Sample #139916: opened 10 Dec, approved 18 Dec, merged 23 Dec after CI performance tests exposed a slowdown. | Not an org in the 2024-2026 GSoC lists |
| `lance-format/lance` | 25 recent merged performance PRs outside four core authors, nearly all dated 24 Dec; one author, Morgan279, wrote 11 of them. | Not an org in the 2024-2026 GSoC lists |
| `Eventual-Inc/Daft` | Outside performance PRs merged through early October (#7566, #7481), but contributor questions on #1881 and #6340 show no maintainer reply. | Not an org in the 2024-2026 GSoC lists |
| `duckdb/duckdb` | 25 recently merged PRs matching performance include many apparently external authors; no badges shown, so affiliation is a guess. | Not an org in the 2024-2026 GSoC lists; MapLibre ran a 2026 project using DuckDB |
| `databendlabs/databend` | Not sampled | Not an org in the 2024-2026 GSoC lists |
| `ray-project/ray` | 6 hand-picked community PRs: 5 merged in 1-45 days, 1 superseded by a team PR with co-author credit. Data community PRs: 498 merged, 345 closed unmerged (raw counts); 158 open data PRs. Stale-bot closures common. | No Ray org or project found 2024-2026, per sibling report G-org-history.md; not re-checked. |
| `ray-project/kuberay` | 1 external PR sampled (#5491): opened Nov 2, first comment Nov 3, review Nov 14, merged Dec 15. Recent merge list shows many Contributor-badged authors. | None found 2024-2026, per sibling report G-org-history.md. |
| `dask/dask` | 471 open PRs. Latest 25 merges: 24 by crusaderky, 1 dependabot. External merges exist but are mostly docs or small fixes. #12682 waited Oct 26 to Nov 17 for first review. | Not on the 2025 or 2026 NumFOCUS ideas lists and no Dask project found, per G-org-history.md. |
| `dask/distributed` | External merges in Nov 2026 include #9391, #9393, #9378; many open AI-tagged PRs. fjetter was removed from CODEOWNERS in Aug 2026. | Same as dask/dask: none found. |
| `dask/dask-expr` | Not sampled; repository is unmaintained. | None found. |
| `apache/airflow` | Sample of 5 external PRs: #79222 and #79378 were reviewed the same day and merged in 4-5 days. #69815, #71769 and #75232 were stale-closed; #75232 got no human review. | G-org-history.md (same folder) records one 2026 Airflow project under ASF (GSOC-329, agent skills, not performance). Not re-verified. |
| `dagster-io/dagster` | Sample of 4 external PRs: #34582 (performance) merged in 1 day; #34316 took 2 months; #34267 and #34629 (both performance) are open with no maintainer review shown. 642 PRs open. | None found for 2024-2026 per G-org-history.md. Not re-verified. |
| `PrefectHQ/prefect` | Sample of 2 external performance PRs: #21707 merged in 3 days, #21977 in 4 days, both by project members or collaborators. 112 PRs open. | None found for 2024-2026 per G-org-history.md. Not re-verified. |
| `huggingface/tokenizers` | Sample: 25 recent merged PRs excluding core authors, mostly outsiders. Two perf PRs read in full (#2882, #2875): first review about 1 day, merged in 5 and 1 days. But #2895, #2889, #2803 show no visible progress. | Hugging Face not found in GSoC 2025 or 2026 org lists |
| `safetensors/safetensors` | Sample: 25 PRs titled perf. Recent merged ones are all by McPatate or TaKO8Ki; outside perf PRs #1040 and #922 open since November, #1040 with no human review. | Not found in 2025 or 2026 lists |
| `ggml-org/llama.cpp` | Sample: 25 recent merged ggml-cpu PRs, most by authors badged Contributor, many apparently hardware-vendor engineers. | Not found in 2025 or 2026 lists |
| `vllm-project/vllm` | Many outside PRs open; review timing not visible in listings, so no claim made. | Not found in 2025 or 2026 lists |
| `triton-inference-server/server` | Sample: 25 closed core PRs; outside perf/race fixes merged (#546, #531, #532, #535). #546 took 26 days. #536/#537 have had only bot review since October. | Not found in 2025 or 2026 lists |
| `triton-lang/triton` | Not sampled | Not found in 2025 or 2026 lists |
| `sgl-project/sglang` | PRs not sampled; issue list dominated by same-day bulk bug reports from a few accounts. | Not found in 2025 or 2026 lists |
| `NVIDIA/TensorRT-LLM` | Not sampled | Not found in 2025 or 2026 lists |
| `huggingface/tokenizers` | Sample: 25 recent merged PRs, mostly SBrandeis, several outside authors. #2882 (outside perf): opened Dec 16, maintainer reply Dec 17, merged Dec 21. 163 PRs open. | No Hugging Face org or accepted project found 2024-2026, per sibling report G-org-history.md. |
| `huggingface/datasets` | Sample: 25 recent merged PRs, many outside authors, 7 merged Dec 23. Perf PR #9386 merged in about a day; perf PR #9192 has no review after 4 weeks. | No Hugging Face org or accepted project found 2024-2026, per sibling report. |
| `huggingface/xet-core` | Sample: 25 merged PRs excluding core authors; k1nkreet (Contributor) has many, three others have one each. Several outside PRs open for weeks or months. | None found, per sibling report. |
| `pytorch/pytorch` | Opened 4 outside or issue-linked PR/issue threads with maintainer replies (e.g. d4l3k, frost-intel). Reviews happen, but merge time not sampled. | No org or project found 2024-2026, per sibling report; PyTorch-Ignite appears under NumFOCUS only. |
| `huggingface/transformers` | Sample: 25 merged PRs matching perf-type words; several apparent outside authors. Review latency not sampled. | None found, per sibling report. |
| `mlflow/mlflow` | Sample: 25 recent merged PRs, mostly maintainers and the mlflow-app bot; at least one labelled community (#27054). | No org or project found 2024-2026, per sibling report. |
| `kubeflow/kubeflow` | Not sampled; no development happens here. | Kubeflow is its own GSoC org 2024-2026 per sibling report; the 2026 ideas page was verified, no 2027 page seen. |
| `kubeflow/pipelines` | PRs not sampled. Issue sample: 25 of 89 perf-type matches, 3 labelled ready, none about performance. | KFP appears as a component in several 2026 Kubeflow project ideas (page verified). |
| `kserve/kserve` | Sample: 25 merged PRs, mostly core contributors. Outside perf fix #6054, open since August, still lacks an eligible approval; stale bot closed its issue repeatedly. | Appears only as a component or web-app project within Kubeflow's GSoC, per sibling report and 2026 ideas page. |
| `bentoml/BentoML` | Sample: 15 newest merged PRs back to Aug 21, mostly docs, CI and skills. Seven Dec 21-23 issues listed without comments. | No org or project found 2024-2026, per sibling report. |
| `kubernetes-sigs/karpenter` | About 8 external perf PRs viewed: first-timer #3310 merged in 19 days, #2990 merged; bpineau's #3711, #3712, #3747, #3749 open without visible approval; #2998 open since May. | Not in CNCF 2025 or 2026 idea lists; 2027 list empty. |
| `kubernetes-sigs/cluster-autoscaler` | 6 external perf PRs viewed: wikoion's benchmark #137 merged Nov 25; iksaif's #282-#284 open, #285 closed as duplicate of merged #248, #286 on hold. | Not in CNCF 2025 or 2026 idea lists. |
| `kubernetes-sigs/kueue` | First 15 merged ok-to-test PRs: 12 authors, all merged Dec 21-24, mostly docs, tests and flakes. Perf merges mostly come from thc1006, kshalot, apullo777. | Not in CNCF 2025 or 2026 idea lists. |
| `kubernetes/autoscaler` | 2 external perf PRs: #10704 reviewed in a day and merged in 19 days with benchmarks; AI-assisted #10101 went rotten and was closed. | Not in CNCF 2025 or 2026 idea lists. |
| `kubernetes/kubernetes` | Listing pages only: many external sig/scheduling perf PRs wait at needs-ok-to-test; first 25 of 796 merged perf PRs mostly from known contributors. | No own heading in 2025 or 2026; subprojects such as etcd and Kubebuilder appeared in 2025. |
| `containerd/containerd` | 25 recently updated merged PRs: dominated by mxpv, samuelkarp, kzys and mikebrow, with a few from others. Affiliations not checked. | Not in CNCF 2025 or 2026 idea lists. |
| `cilium/cilium` | Not sampled. | Not in CNCF 2025 or 2026 idea lists. |
| `envoyproxy/envoy` | Not sampled. | Not in CNCF 2025 or 2026 idea lists. |
| `prometheus/prometheus` | Sample of 3 merged: external #18815 waited about 5 months for first human review; external #20900 merged; member #20898 reviewed same day. 734 open PRs. | Section in CNCF 2024 ideas file; none in 2025 or 2026 files. 2027 file has no ideas yet. |
| `grafana/loki` | Sample of 2 open external PRs: #26893 got constructive review in about 6 days; #26298 none since 6 Nov, with CLA and signing unresolved. | Not found; not searched beyond CNCF files. |
| `grafana/tempo` | Sample of 1: external #7816 open since 26 Aug, maintainer friendly, blocked on nits, commit signature and CLA. | Not found; not searched beyond CNCF files. |
| `open-telemetry/opentelemetry-collector` | Listing only (25 PRs): several external perf PRs open or stale with 6-39 comments. No first-review times sampled. | No OpenTelemetry heading in CNCF 2024-2026 files; Jaeger, built on the Collector, appears in all three. |
| `open-telemetry/opentelemetry-collector-contrib` | Listing only (25 merged): mostly regulars and renovate. New perf issues are claimed within a day or so (#54341, #54827). | As for core. |
| `VictoriaMetrics/VictoriaMetrics` | Sample of 2 issues: outsiders offered fixes, but staff member f41gh7 holds assignment on both and questioned need on #11935. | Not checked. |
| `thanos-io/thanos` | No PRs sampled. Many recent issues show 0-2 comments and no labels, suggesting thin triage. | No Thanos heading in CNCF 2024-2026 files. |
| `grafana/mimir` | No PRs sampled. | Not found; not searched beyond CNCF files. |
| `quickwit-oss/quickwit` | Sample of 3 external PRs: #6845 waited 11 weeks for human review, then merged in 5 days; #7126 and #7155 showed bot reviews only. | Not found; not searched beyond CNCF files. |
| `zarr-developers/zarr-python` | External perf PR #4382 opened Sep 20, reviewed and merged Sep 23; #4172 and #4705 also merged. #4719 and #4517 (perf) still await review. #4559 withdrawn over design objections. | Not on NumFOCUS 2026 list. A commented-out block, apparently 2025, links a Zarr ideas page. No accepted project found. |
| `apache/datafusion-ballista` | Of the 25 most recently updated merged PRs, six authors look external. Perf PR #3061 opened Dec 15, approved and merged Dec 22. | Possible through ASF; no Ballista project verified. |
| `apache/fluss` | #3529 (client perf): same-day review Jun 25 asking for benchmarks and flamegraphs, reworked, merged Jul 3. One contributor covers most KV perf work. | Sibling report records a passed 2026 ASF project, RoaringBitmap integration; not re-verified here. |
| `datafusion-contrib/datafusion-distributed` | One 25-PR page shows recent merges from several outside contributors (LuQQiu, tomwhite, netgusto, AdamGS, barbarj). | None found; would depend on the ASF donation. |
| `apache/paimon-rust` | #1568 opened Nov 30, reviewed next day with a regression found by the maintainer's own probe, merged Dec 15. | Possible through ASF; not verified. |
| `quickwit-oss/tantivy` | Recent external merges are mostly small; many first-time PRs open. Perf issues #3287, #3324, #3351 got a claim or PR quickly. | None found. |
| `slatedb/slatedb` | Contributors' perf PRs merged in December (#2350, #2333, #2330) with 15-22 comments each. | None found. |
| `fjall-rs/lsm-tree` | 25-PR page: one external merge since August (#337); at least seven external PRs open, two of them perf. | None found. |
| `apache/fory` | Not sampled. | Possible through ASF; not verified. |
| `valkey-io/valkey` | Not sampled. | None found. |
| `lakehq/sail` | In 25 listed PRs, most merges are by one core developer; most outside authors' PRs are still open. | None found. |
| `feldera/feldera` | Not sampled. | None found. |
