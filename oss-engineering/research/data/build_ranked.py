#!/usr/bin/env python3
"""Builds research/ranked-opportunities.md from the structured research data.

Inputs (same directory):
  wave-cde-structured.json   deep-evaluation dossiers, skeptic verdicts, arrow-rs hunt
  wave-ab-structured.json    first-wave screening and the six initial leads
  adjudication.json          the lead's final ratings and the entry for the selected contribution
Run:  python3 build_ranked.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "ranked-opportunities.md")

cde = json.load(open(os.path.join(HERE, "wave-cde-structured.json")))
ab = json.load(open(os.path.join(HERE, "wave-ab-structured.json")))
adj = json.load(open(os.path.join(HERE, "adjudication.json")))

WEIGHTS = [
    ("impact", "Production user impact", 18),
    ("benefit", "Measurable performance benefit", 15),
    ("depth", "Technical depth", 12),
    ("demand", "Maintainer demand", 12),
    ("reproducibility", "Reproducibility", 10),
    ("feasibility", "Feasibility", 10),
    ("ownership", "Long-term ownership", 8),
    ("gsoc", "GSoC relevance", 7),
    ("portfolio", "Portfolio value", 5),
    ("reviewability", "Reviewability", 3),
]


def one_line(s):
    return " ".join(str(s).split())


def bullets(s):
    """Render multi-line agent text as markdown bullets, one per source line."""
    lines = [l.strip() for l in str(s).split("\n") if l.strip()]
    if len(lines) <= 1:
        return one_line(s)
    out = []
    for l in lines:
        l = l.lstrip("-").strip()
        out.append(f"  - {l}")
    return "\n" + "\n".join(out)


entries = {}
for x in cde["dossiers"]:
    d, v = x["dossier"], x["verify"]
    scores = v.get("corrected_scores") or d["scores"]
    pens = v.get("corrected_penalties")
    if pens is None:
        pens = d.get("penalties", [])
    entries[d["id"]] = dict(
        id=d["id"], repo=d["repo"], url=d["issue_url"], title=d["title"],
        checked=d["last_checked_utc"], sha=d["upstream_sha"], status=d["status_today"],
        availability=v.get("availability_after_check") or d["availability"],
        availability_evidence=d["availability_evidence"],
        policy_class=d["policy_class"], first_step=d["policy_first_step"],
        problem=d["problem"], user_impact=d["user_impact"], files=d["relevant_files"],
        existing=d["existing_implementation"], reproduced=d["reproduced"],
        evidence=d["reproduction_summary"], root_cause=d["root_cause"],
        root_cause_confidence=d["root_cause_confidence"], fix_options=d["fix_options"],
        recommended=d["recommended_fix"], bench=d["benchmark_strategy"],
        risks=d["correctness_risks"], maintainers=d["maintainer_activity"],
        related=d["related_prs"], effort=d["effort_human_days"], gsoc=d["gsoc_relevance"],
        rejection=d["rejection_reasons"], scores=scores, penalties=pens,
        dossier_scores=d["scores"], dossier_penalties=d.get("penalties", []),
        confidence=d["confidence"], verdict=v["verdict"],
        competing=v["missed_competing_work"], evidence_problems=v["evidence_problems"],
        corrections=v["key_corrections"], policy_problems=v.get("policy_problems", ""),
        dossier_file=f"dossiers/{d['id']}.md", verify_file=f"dossiers/{d['id']}.verify.md",
    )

# The selected contribution has no dossier from the deep-evaluation wave; its entry is
# written by the lead from the dedicated investigation.
for e in adj.get("extra_entries", []):
    entries[e["id"]] = e

for k, e in entries.items():
    e["subtotal"] = sum(e["scores"].values())
    e["pen_total"] = sum(p["points"] for p in e["penalties"])
    e["net"] = e["subtotal"] + e["pen_total"]
    e.update(adj["ratings"].get(k, {}))

ranked = sorted(entries.values(), key=lambda e: (-e["net"], e["id"]))
top = ranked[:10]
rest = ranked[10:]

L = []
A = L.append
A("# Ranked opportunity report")
A("")
A(f"Last updated: {adj['updated_utc']} UTC. Every issue status below was read on the date shown in its own entry; statuses change, so re-check before acting.")
A("")
A(adj["summary_md"].strip())
A("")
A("## How to read this report")
A("")
A("- **Verified** means an agent read the page or code, or ran the command, and an independent skeptic agent then re-checked it. **Measured** numbers come from runs on the shared 4-vCPU machine described in `../benchmarks/environment/environment.md`; counts and byte totals are deterministic, wall-clock timings from the research waves are indicative only because other agents were running. **Inferred** and **unverified** statements are marked as such in the dossiers.")
A("- Scores use the weights from the mission brief. The numbers shown are the skeptic's corrected scores, not the investigator's own, except where a note says the lead changed them. Penalties are listed separately. No acceptance probability is given anywhere, because none can be known.")
A("- GitHub was read through a page summariser, which can drop comments. Competing-work searches list what was searched; absence of evidence is not proof.")
A("- Nothing in this report has been posted, filed or submitted anywhere.")
A("")
A("## Scoring weights")
A("")
A("| Criterion | Weight |")
A("|---|---|")
for _, name, w in WEIGHTS:
    A(f"| {name} | {w} |")
A("| **Total** | **100** |")
A("")
A("Penalties applied where found: active competing pull request or claim, unclear maintainer interest, missing or unreliable benchmarks, hardware we do not have, compatibility risk, unclear requirements. A conflict with a project's AI or contribution policy excludes the opportunity from agent-prepared work; it is not a point penalty.")
A("")
A("## Coverage")
A("")
A(adj["coverage_md"].strip())
A("")
A("## Top 10")
A("")
A("| Rank | Opportunity | Repository | Score (subtotal + penalties) | Availability | Skeptic verdict | Readiness |")
A("|---|---|---|---|---|---|---|")
for i, e in enumerate(top, 1):
    A(f"| {i} | [{one_line(e['title'])}]({e['url'].split(' ')[0]}) | {e['repo']} | **{e['net']}** ({e['subtotal']} {e['pen_total']:+d}) | {e['availability']} | {e['verdict']} | {e.get('readiness','Reproduced')} |")
A("")
A("## Top 3 to act on now, and the one primary contribution")
A("")
A(adj["top3_md"].strip())
A("")
A("## Separate ratings for the top 10")
A("")
A("| Rank | Opportunity | Difficulty | Impact | Evidence confidence | Effort (person-days) | Maintenance burden | Review complexity | Community alignment |")
A("|---|---|---|---|---|---|---|---|---|")
for i, e in enumerate(top, 1):
    A(f"| {i} | {e['id']} | {e.get('difficulty','?')} | {e.get('impact_rating','?')} | {e.get('evidence_confidence','?')} | {one_line(e.get('effort_short', e['effort']))} | {e.get('maintenance','?')} | {e.get('review_complexity','?')} | {e.get('alignment','?')} |")
A("")
A("## Details of the top 10")
A("")
for i, e in enumerate(top, 1):
    A(f"### {i}. {one_line(e['title'])}")
    A("")
    A(f"1. **Repository:** {e['repo']}")
    A(f"2. **Issue or source:** {e['url']}")
    A(f"3. **Status:** {one_line(e['status'])}")
    A(f"4. **Last checked:** {e['checked']} (upstream commit `{e['sha']}`)")
    A(f"5. **Problem:** {one_line(e['problem'])}")
    A(f"6. **User impact:** {one_line(e['user_impact'])}")
    A(f"7. **Source files:** {one_line(e['files'])}")
    A(f"8. **Existing implementation:** {one_line(e['existing'])}")
    A(f"9. **Root cause** (confidence: {e['root_cause_confidence']}): {one_line(e['root_cause'])}")
    A(f"10. **Evidence** (reproduced locally: {e['reproduced']}): {one_line(e['evidence'])}")
    A(f"11. **Proposed investigation:** {one_line(e.get('next_investigation','See the skeptic corrections below.'))}")
    A(f"12. **Possible implementation:** {bullets(e['fix_options'])}")
    A(f"    Recommended: {one_line(e['recommended'])}")
    A(f"13. **Benchmark strategy:** {one_line(e['bench'])}")
    A(f"14. **Correctness risks:** {one_line(e['risks'])}")
    A(f"15. **Effort:** {one_line(e['effort'])}")
    A(f"16. **Hardware:** {one_line(e.get('hardware','Ordinary x86-64 machine; no GPU.'))}")
    A(f"17. **Maintainer activity:** {one_line(e['maintainers'])}")
    A(f"18. **Related pull requests:** {one_line(e['related'])}")
    A(f"19. **Competing work** (skeptic's independent search): {bullets(e['competing'])}")
    A(f"    Availability: **{e['availability']}**. {one_line(e['availability_evidence'])}")
    A(f"20. **Contribution instructions (first step):** {one_line(e['first_step'])}")
    A(f"21. **AI policy class:** {e['policy_class']}. See `contribution-policies.md`.")
    A(f"22. **GSoC relevance:** {one_line(e['gsoc'])}")
    row = " + ".join(f"{name.split()[0].lower()} {e['scores'][k]}/{w}" for k, name, w in WEIGHTS)
    A(f"23. **Weighted score:** {e['subtotal']} before penalties ({row}); penalties {e['pen_total']:+d}; **net {e['net']}**.")
    for p in e["penalties"]:
        A(f"    - {p['points']:+d}: {one_line(p['reason'])}")
    A(f"24. **Confidence:** {e['confidence']}. Skeptic verdict: {e['verdict']}.")
    A(f"25. **Reasons against:** {one_line(e['rejection'])}")
    A("")
    A(f"**Skeptic's corrections:** {bullets(e['corrections'])}")
    A("")
    if e.get("lead_note"):
        A(f"**Lead's note:** {one_line(e['lead_note'])}")
        A("")
    A(f"Files: `{e['dossier_file']}`" + (f", `{e['verify_file']}`" if e.get("verify_file") else "") + ".")
    A("")

A("## Other qualified opportunities")
A("")
A("Deeply evaluated, reproduced locally, and ranked below the top 10.")
A("")
A("| Rank | Opportunity | Repository | Net score | Availability | Verdict | Main reason it ranks lower |")
A("|---|---|---|---|---|---|---|")
for i, e in enumerate(rest, 11):
    A(f"| {i} | [{one_line(e['title'])}]({e['url'].split(' ')[0]}) | {e['repo']} | {e['net']} ({e['subtotal']} {e['pen_total']:+d}) | {e['availability']} | {e['verdict']} | {one_line(e.get('lower_reason', e['rejection']))[:260]} |")
A("")
A("### Further findings from the arrow-rs profiling hunt")
A("")
A(f"Unreported problems found by reading and measuring arrow-rs at `{cde['hunt']['upstream_sha'][:12]}` (full report: `raw/C-arrow-rs-hunt.md`). They were reproduced once and have not been through a second independent check, so they carry no score yet. The first finding is the selected contribution above.")
A("")
A("| # | Finding | Where | Confidence | Why it is not first |")
A("|---|---|---|---|---|")
for n, f in enumerate(cde["hunt"]["findings"], 1):
    if n == 1:
        continue
    A(f"| H{n} | {one_line(f['title'])} | {one_line(f['location'])} | {f['confidence']} | {one_line(f['risks'])} |")
A("")
A(adj["extra_findings_md"].strip())
A("")
A("## The six initial leads")
A("")
A("All six were re-validated against upstream on 2026-12-24. None is a suitable primary target.")
A("")
A("| Lead | Present at upstream HEAD | Who is working on it | Verdict |")
A("|---|---|---|---|")
for l in adj["leads"]:
    A(f"| {l['lead']} | {l['present']} | {l['owner']} | {l['verdict']} |")
A("")
A("Details: `raw/L-*.md` and `competing-work.md`.")
A("")
A("## Excluded")
A("")
A(adj["excluded_md"].strip())
A("")
A("## What would change this ranking")
A("")
A(adj["change_md"].strip())
A("")

open(OUT, "w").write("\n".join(L))
print("wrote", os.path.normpath(OUT), "lines:", len(L))
print("top10:", [(e["id"], e["net"]) for e in top])
print("rest:", [(e["id"], e["net"]) for e in rest])
