#!/usr/bin/env python3
"""Writes adjudication.json: the lead's final ratings and report text.

The selected contribution's entry is read from arrow-rs-sort-entry.json, which is
written from the dedicated investigation (investigations/arrow-rs-sort-sliced).
Run:  python3 make_adjudication.py && python3 build_ranked.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
entry = json.load(open(os.path.join(HERE, "arrow-rs-sort-entry.json")))

ratings = {
    "arrow-rs-sort-sliced": dict(
        readiness=entry.get("readiness", "Reproduced"),
        difficulty="Low to medium", impact_rating="Medium", evidence_confidence="High",
        effort_short=entry.get("effort_short", "2-4 for the owner to review, rerun and submit"),
        maintenance="Low", review_complexity="Low",
        alignment="Medium to high: four fixes of the same class merged in 2025 and 2026; no maintainer response recorded",
        hardware="Any x86-64 or aarch64 machine. A quiet machine is needed for timings; allocation counts are deterministic.",
        next_investigation=entry.get("next_investigation", ""),
        lead_note=entry.get("lead_note", ""),
    ),
    "calcite-7903": dict(
        readiness="Root cause identified (two prototype fixes)",
        difficulty="High", impact_rating="Low to medium", evidence_confidence="High",
        effort_short="8-12 (3-4 for option A alone)", maintenance="Medium",
        review_complexity="High", alignment="Medium: reporter was asked to log it; no maintainer reply since",
        hardware="Any 4-core machine with a JDK. Memo counts are deterministic.",
        next_investigation="After Arrow enters review, recheck ownership. In a clean checkout, measure TPC-H and TPC-DS with top-down planning enabled and test a custom convention that does not derive traits from metadata. Wait for 1.43.0 before a planner pull request.",
        lead_note="The [December 28 status check](../portfolio/contribution-log.md#1-active-work) found the issue open and unassigned. The two patches are experiments. The measurements refer to the original code snapshot. It ranks second because it needs two non-default flags, GSoC relevance is weak, and Calcite reviewers reacted badly to long AI-assisted write-ups in September 2026. It is the recommended complementary track, started only after the Arrow work is in review.",
    ),
    "hf-datasets-formatters": dict(
        readiness="Reproduced (prototype measured)",
        difficulty="Low", impact_rating="Medium", evidence_confidence="High",
        effort_short="1-3", maintenance="Low", review_complexity="Low",
        alignment="Medium: a maintainer hinted at this follow-up, but the project prefers to write most changes itself",
        hardware="CPU laptop with NumPy, JAX and TensorFlow installed.",
        next_investigation="Re-measure on an idle machine with a real streaming dataset; run the torch formatter tests because the shared helper moves; re-check for a pull request from the maintainer or the earlier asker just before any public step.",
        lead_note="Good small change, but in a project with no contributor ladder and no GSoC route. Outside the chosen ecosystem, so it is not scheduled.",
    ),
    "polars-25707": dict(
        readiness="Reproduced (no patched build yet)",
        difficulty="Medium", impact_rating="Medium", evidence_confidence="High for sizes, medium for timings",
        effort_short="3-5", maintenance="Low", review_complexity="Medium",
        alignment="Low to medium: labelled low priority; no agreed design",
        hardware="At least 8 GB RAM for the build; a test above 4 GiB needs more memory than this machine has.",
        next_investigation="Build a patched Polars and measure encode peak memory; nobody has yet. Confirm the regression shipped in 1.36.0.",
        lead_note="Polars forbids agents from interacting with the repository and requires human-written pull request text, so only the owner could carry this, after asking on the issue.",
    ),
    "vortex-12071": dict(
        readiness="Reproduced (22-line prototype)",
        difficulty="Medium", impact_rating="Low", evidence_confidence="High",
        effort_short="4-6", maintenance="Low", review_complexity="Medium",
        alignment="Medium to high: maintainer-filed issue; a maintainer's open pull request already uses the same guard",
        hardware="Ordinary x86-64 machine.",
        next_investigation="Handle or test statistics propagation on the nullable path; drop Widen from the prototype; quote only in-binary ratios.",
        lead_note="Real but small effect (about 1.4-1.55x on the shape real files contain, no query-level effect expected). Ask first because of the maintainer's pull request #12823.",
    ),
    "tokenizers-2927": dict(
        readiness="Reproduced (local prototype)",
        difficulty="Medium", impact_rating="Medium to high", evidence_confidence="High",
        effort_short="2-4", maintenance="Low", review_complexity="Medium",
        alignment="Medium: the maintainer fixed the sister issue himself and closed an outside draft",
        hardware="Ordinary machine; tokbench runs need it quiet.",
        next_investigation="Report live heap and RSS separately; include the four-thread Llama-2 case; re-check the issue immediately before commenting because the maintainer may fix it first.",
        lead_note="Memory retention after one long input is a real production problem. High race risk and no ladder or GSoC route in this project.",
    ),
    "dagster-34675": dict(
        readiness="Reproduced (prototype passes 276 targeted tests)",
        difficulty="Low", impact_rating="Medium", evidence_confidence="High",
        effort_short="1-2", maintenance="Low", review_complexity="Low",
        alignment="Medium: a maintainer suggested this approach 14 months ago; the new issue is untriaged",
        hardware="A laptop.",
        next_investigation="Re-run the refresh benchmark with distinct policies; restore the clone to master before any 'before' number; track draft pull requests #34478 and #34481.",
        lead_note="Clean and quick, but two draft pull requests would remove much of the cost another way. Outside the chosen ecosystem.",
    ),
    "pinot-20465": dict(
        readiness="Reproduced on released jars (master not built)",
        difficulty="High", impact_rating="Medium", evidence_confidence="Medium",
        effort_short="8-12 or more", maintenance="Medium", review_complexity="High",
        alignment="Medium: the maintainer planned these parts himself and invited nobody",
        hardware="JDK 25, ordinary x86-64 machine; JMH on a quiet machine.",
        next_investigation="Repeat on a master build with JMH; design the decision at execution time in AndDocIdSet/OrDocIdSet, because the prototype slows three query shapes by up to about 2x.",
        lead_note="Deep work with real gains for the default push-down setting, but the prototype regresses other shapes and the maintainer may do it himself.",
    ),
    "zarr-4293": dict(
        readiness="Reproduced (patch measured)",
        difficulty="Low", impact_rating="Medium", evidence_confidence="High for counts",
        effort_short="1-2", maintenance="Low", review_complexity="Low",
        alignment="Medium: the question of which fix is acceptable has had no answer since October 28",
        hardware="Ordinary machine; idle for timings.",
        next_investigation="Offer both variants as a choice; describe it as part of the issue, not a fix for it.",
        lead_note="Zarr forbids pasting AI-generated text into comments and pull request descriptions and requires a human attestation; the owner would have to write all of it.",
    ),
    "spark-62350": dict(
        readiness="Reproduced (prototype passes 379 Catalyst tests)",
        difficulty="High", impact_rating="Medium", evidence_confidence="High for node counts",
        effort_short="6-9 plus waiting on the reporter", maintenance="Medium",
        review_complexity="High", alignment="Low to medium: the reporter is a committer who deferred the sibling case",
        hardware="Ordinary laptop plus fork CI.",
        next_investigation="Raise the column-operand DELETE/UPDATE case; run the golden-file, sql/core and plan-stability suites; plan a separate ticket for the constant-column scope.",
        lead_note="Exponential optimiser time is a strong finding, but an open pull request rewrites the same condition and the reporter may take it.",
    ),
}

lower = {
    "arrow-rs-parquet-dict": "Another contributor stated interest on #11303, which covers both options; the simple option slows small-value BINARY scans by about 15% as prototyped; with the same allocator arrow-rs is already faster than parquet-cpp.",
    "delta-kernel-3235": "No maintainer reply; open bug #4683 may change how pruned Adds are tracked in the same visitor; no reliable peak-memory gain on multi-commit ranges.",
    "karpenter-3744": "The recommended core change saves about 6% of AWS calls in the simulation and slows node cleanup; the larger saving is in the AWS provider and is unverified on real EC2.",
    "airflow-66158": "Real and unfixed but niche; the reported symptom is owned by open pull request #79253. Siblings #71721 and #69814 score higher (about 48 each, rough) and need their own check.",
    "ballista-2674": "The claimed slowdown was not reproduced: the model shows about 1% or less lost to the lock for uniform keys. At most a benchmark-first pull request with a null result expected.",
    "ray-63812": "The maintainer discourages investment in autoscaler v1 and the reporter already published a full patch. A separate v2 finding (deep copy per pending placement group) needs its own evaluation and overlaps open pull request #68679.",
    "arrow-rs-base64": "The minify kernel merged on 2026-12-23 removes nearly all of the measured cost when called first; the reporter has an outstanding offer to open the pull request.",
}
for k, v in lower.items():
    ratings[k] = dict(lower_reason=v)

summary_md = entry["summary_md"]

coverage_md = """
- **Repositories screened: 83** entries (81 distinct repositories) across eleven domains: Apache query engines, Apache big-data systems, table formats and storage, analytical engines, distributed computing, orchestration, AI inference, ML infrastructure, cloud platform, observability, and emerging projects. Table: `repository-inventory.md`. Policies: `contribution-policies.md`.
- **Candidate opportunities from screening: 46**, each checked for competing work (`competing-work.md`).
- **Deeply evaluated: 16 opportunities in 15 repositories** (apache/calcite, apache/arrow-rs, apache/airflow, dagster-io/dagster, huggingface/datasets, huggingface/tokenizers, pola-rs/polars, zarr-developers/zarr-python, apache/pinot, apache/spark, apache/datafusion-ballista, ray-project/ray, delta-io/delta-kernel-rs, kubernetes-sigs/karpenter, vortex-data/vortex). Each had a local investigation and a separate review. Some used released packages. The Ballista result is a stand-alone model only. Result: 7 confirmed, 9 weakened, 0 refuted; every score went down on checking, by 4 to 10 points.
- **Own profiling: 6 unreported performance problems** found in arrow-rs (`raw/C-arrow-rs-hunt.md`); two more were dropped because a maintainer already owns them.
- **Qualified opportunities listed here: 24** (the selected contribution, 16 dossiers, 5 further hunt findings, and 2 unscored findings that surfaced during evaluation).
- **Initial leads: 6**, all re-validated, none suitable as a primary target.
- Agents used: 19 in the screening wave, 34 in the deep-evaluation wave, plus the investigation and review waves for the selected contribution. Models: orchestration by the session model; workers on the model tier and effort the owner asked for. The benchmark environment was a shared VM.
"""

top3_md = entry["top3_md"]

extra_findings_md = """
Two more findings surfaced inside dossiers and are **not scored** because they have not had their own availability check or skeptic pass:

- **Ray autoscaler v2 deep-copies every node per pending placement group** (found while evaluating ray-63812). 200 groups on 4,000 full nodes took 28.2 s; a shallow-list experiment took 1.6 s with equal launch counts and 622 tests passing (indicative timings). Open pull request #68679 changes the same gang-scheduling loop, and no real user report was found. See `dossiers/ray-63812.md` and its `.verify.md`.
- **Airflow siblings #71721 (masking key cache) and #69814** (found while evaluating airflow-66158). The skeptic's rough net score is about 48 each. #71721's patch in #75232 needs rework after #73797; #69814's benefit still needs reproducing. See `dossiers/airflow-66158.verify.md`.
"""

leads = [
    dict(lead="[datafusion #26937](https://github.com/apache/datafusion/issues/26937) GenericDistinctBuffer::size under-reports memory", present="Yes", owner="Issue author has open PR #26941", verdict="Complementary only"),
    dict(lead="[datafusion #20942](https://github.com/apache/datafusion/issues/20942) MultiDistinctToCrossJoin", present="Yes", owner="A PMC member's complete PR #20940 lapsed on 2026-05-29; direction mixed", verdict="Complementary only"),
    dict(lead="[datafusion #23978](https://github.com/apache/datafusion/issues/23978) page-index load bypasses FileMetadataCache", present="Yes", owner="Open PR #27488, approved by one committer, design issue #28560", verdict="Complementary only"),
    dict(lead="[ray #67565](https://github.com/ray-project/ray/issues/67565) Parquet statistics pruning", present="No: fixed by merged PR #68916", owner="Follow-up #69388 is owned", verdict="Reject"),
    dict(lead="[ray #66999](https://github.com/ray-project/ray/issues/66999) ORC stripe split", present="Yes", owner="Issue author's draft PR #67278", verdict="Complementary only"),
    dict(lead="[ray #66995](https://github.com/ray-project/ray/issues/66995) ORC statistics pruning", present="Yes", owner="Issue author's draft PRs #67274 and #67278", verdict="Complementary only"),
]

excluded_md = """
- **Apache DataFusion, for agent-prepared work.** Its AI policy says it does "not accept contributions from fully autonomous agents" and tells an agent working without "meaningful, task-specific human supervision" to stop and to "exclude this repository from future autonomous contribution attempts". The three DataFusion leads are therefore research only. DataFusion remains part of the recommended ecosystem for work the owner personally directs and supervises task by task. In this investigation DataFusion was only read and built locally to measure downstream impact of the arrow-rs problem; nothing was prepared for it.
- **DuckDB.** Its policy prohibits AI-generated contributions.
- **Anything needing a GPU or paid infrastructure** (vLLM, SGLang, llama.cpp GPU paths, large-cluster benchmarks): not measurable here, and no charges were authorised.
- **Issues owned by someone else**: the six initial leads above; arrow-rs IPC writer problems for sliced ListView and dense unions (owned by a maintainer, #12182/#12185 and #12183/#12186).
- **Projects with no realistic path to maintainer status for an unaffiliated contributor** are not excluded from one-off fixes but are excluded as the primary ecosystem: Ray, Hugging Face libraries, Karpenter (see `raw/B-governance.md`).
"""

change_md = """
- The owner's answers on GSoC eligibility (student status, existing public contributions, earlier GSoC participation). If the owner is not a student and already has many merged pull requests, GSoC may not be open to them and the plan becomes a pure committer-path plan.
- A maintainer taking or fixing any item first. Fresh performance issues in these projects are often claimed within hours.
- Apache DataFusion or Arrow publishing (or not publishing) GSoC 2027 ideas under the ASF umbrella; the DataFusion thread was undecided when read.
- The owner choosing to supervise a specific DataFusion task personally, which would make DataFusion items eligible.
- Benchmark results on a quiet machine contradicting the indicative timings from the research waves.
"""

json.dump(
    dict(
        updated_utc=entry["updated_utc"], summary_md=summary_md, coverage_md=coverage_md,
        top3_md=top3_md, extra_findings_md=extra_findings_md, leads=leads,
        excluded_md=excluded_md, change_md=change_md, ratings=ratings,
        extra_entries=[entry["entry"]],
    ),
    open(os.path.join(HERE, "adjudication.json"), "w"), indent=1,
)
print("wrote adjudication.json")
