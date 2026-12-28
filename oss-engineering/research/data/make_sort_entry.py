#!/usr/bin/env python3
"""Writes arrow-rs-sort-entry.json: the lead's entry for the selected contribution.

The selected item uses the pinned reproduction, the benchmark reports and
the review record. To regenerate the entry and ranked report, run:
    python3 make_sort_entry.py && python3 make_adjudication.py && python3 build_ranked.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
READINESS = sys.argv[1] if len(sys.argv) > 1 else "Ready for owner review"
UPDATED = sys.argv[2] if len(sys.argv) > 2 else "2026-12-28 02:23"

SHA = "11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a"

CURRENT = "aa1980e4f29f03b730d1448a38985508e10cfe28"

entry = dict(
    id="arrow-rs-sort-sliced",
    repo="apache/arrow-rs",
    url=f"https://github.com/apache/arrow-rs/blob/{SHA}/arrow-ord/src/sort.rs#L564-L605 (found by profiling)",
    title="`sort_to_indices` on a sliced List or ListView ranks the parent's whole child array",
    checked="2026-12-28",
    sha=CURRENT[:12],
    status=f"Reproduced on 60.2.0, 60.3.0 and {SHA[:8]}. Both target files were unchanged at {CURRENT[:8]}, still main at 02:21 UTC on December 28. The 60.3.0 sort kernel is also byte-identical. Searches on December 25, 27 and 28 found no matching issue or pull request.",
    availability="available",
    availability_evidence="The closest items cover the row format (#7993), cast (#11359) and the `values()` API (#7992). Pull request #12823 changes lexsort in the same file. Recheck the open test migration #12434 and search for new work before filing.",
    policy_class="disclosure_required",
    first_step="Review the standalone List and LargeList pair and rerun the tests and benchmarks. Hold the wider version because of the unsliced ListView cost. The owner decides whether to open an issue, enable fork CI and prepare a benchmark-first pull request that discloses AI assistance.",
    problem="`sort_list` and `sort_list_view` rank `array.values()` before sorting the rows. A slice of List, LargeList, ListView or LargeListView retains the whole child. Sorting many small slices can repeatedly rank the same values.",
    user_impact="One list key on sliced data. In the original ten-round measurements of version 4, sorting a 4,096-row slice of a 262,144-row parent took 35.18–53.28 ms before and 0.408–0.691 ms after the change across four cases. For 128 contiguous slices of an Int64 List, requested bytes fell from 2.70 GB to 29.4 MB. Downstream experiments found a path through DataFusion 56 single-key sorts over large in-memory or IPC batches. Frequency in real workloads is unknown.",
    files="`arrow-ord/src/sort.rs` (`sort_list` line 564, `sort_list_view` line 584, `child_rank` line 662); `arrow-ord/src/rank.rs`; `arrow-array/src/array/list_array.rs:415` and `list_view_array.rs:387` (slice keeps the child); `arrow/benches/sort_kernel.rs`.",
    existing="`child_rank(array.values())` assigns every child element a rank with one sort of the child, then each row becomes a slice of ranks and the rows are sorted by comparing those slices. Introduced for lists by #4613 (release 46.0.0, 2023) and for list views by #9347 (release 58.0.0, 2026). FixedSizeList is unaffected because its `slice` slices the child.",
    reproduced="yes",
    evidence="For Int64 List with lengths 0–8 and no nulls, sorting one slice requested 21,139,088 bytes before and 461,860 after. The compact baseline requested 461,748. The repeat on a second VM matched all 33 allocation cases on both sides. The [narrower change](../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md) kept the List savings and left compact allocation totals unchanged. All 20 sliced List pairs improved. Median time fell from 32.00 to 0.480 ms with nulls and from 38.50 to 0.566 ms for four values per row.",
    root_cause="Both array types share the original child on slicing. The list sort passes that entire child to `child_rank`. A positive limit still pays for ranking. A zero limit exits early.",
    root_cause_confidence="high",
    fix_options="A. Rank the first through last offset range for lists. For list views use the lowest offset through the largest end of all nonempty rows, including null rows. Rebase indices and handle empty rows separately. Version 4 tests this for all four types. The smaller alternative restricts the change to List and LargeList and borrows the full child when possible.\nB. Also mask unused values inside a sparse list view range. This adds a threshold and a second path. Deferred.\nC. Replace ranking with a row comparator. This would alter the cost of all list sorts. Outside this contribution.",
    recommended="Review [the List and LargeList pair](../implementation/arrow-rs-sort-sliced/list-only/), with benchmarks first. Version 4 missed the performance goal for unsliced ListViews. See [the contribution report](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md) for verification and trade-offs.",
    bench="Eight Criterion cases cover sliced and compact List and ListView arrays with four values per row or random lengths with nulls. Each run sorts 4,096 rows. The slice comes from a 262,144-row parent. Ten alternating pairs, raw samples, allocation counts, instruction counts and separate mixed-empty-row tests are archived. The original VM varied even at low load. The narrower pair has its own four cases, both instruction profiles and ListView controls.",
    risks="Version 4 was 24.7% slower on shuffled half-empty, half-singleton ListViews on the newer revision and 55.7% slower with a limit of one. The narrower pair leaves ListView unchanged. Both still rank values hidden within null List rows. The smaller patch adds 21–22 instructions per measured full-size List sort by default. With one codegen unit the presorted singleton case used 2.63% more instructions.",
    maintainers="No CODEOWNERS file. Recent approvals and merges in arrow-ord came from Jefffrey, alamb and Rich-T-kid; Dandandan comments on sort performance. Four fixes of the same class were merged in 2025 and 2026 (#7996, #11270, #11359, #11360). Maintainers are closing pull requests they take for unattended AI output, including some that disclosed AI use (#12615, #12791), and say they prioritise regular contributors (issue #11808).",
    related="#7996 (row format, sliced lists), #11359 (cast, same range rule in private helpers), #11360 (take), #11270 (concat), #12184 (`minify` kernel, merged 2026-12-23), #4613 and #9347 (introduced the code), #12823 (open, same file, different function), #12742 (changes how DataFusion would size list slices).",
    effort="The owner still needs to review the change, run the checks, write the submission and handle any review. Duration depends on familiarity with Arrow.",
    gsoc="Low. Apache Arrow had no GSoC project in 2024-2026 and a PMC member said in February 2026 that no Arrow implementation planned to take part. The value is for the committer path, not GSoC.",
    rejection="The audience is narrow and maintainer demand is unconfirmed. Version 4 adds work on unsliced ListViews. The narrower pair does not address that type. Arrow #12742 changed size accounting in 60.3.0 and could reduce the downstream effect for narrow slices. That interaction remains an inference.",
    scores=dict(impact=6, benefit=12, depth=5, demand=5, reproducibility=10, feasibility=9, ownership=6, gsoc=1, portfolio=3, reviewability=3),
    penalties=[
        dict(reason="Demand is unconfirmed and the project closes poorly reviewed AI submissions", points=-3),
        dict(reason="Original four-type scope adds work to compact ListViews. The narrower alternative defers ListView.", points=-1),
    ],
    confidence="high for the defect and the fix; low for how many users meet it",
    verdict="confirmed",
    competing="The December 25 review inspected open pull-request merge refs. The December 27 follow-up searched GitHub issues and pull requests by functions, type and symptoms. No matching fix was found. The later search did not repeat the full merge-ref sweep or cover discussions and mailing lists.",
    corrections="An empty list view row may point outside the visible range. Version 4 skips those offsets and includes nonempty null rows in its bounds.\nVersion 4 adds eight benchmarks. The single upstream unit test uses i32 offsets and no limit. The wider coverage comes from the separate oracle.\nCompact timings were noisy. The [mixed-row measurements](../benchmarks/candidate/arrow-rs-sort-sliced-follow-up.md) show a consistent penalty for particular arrangements. The historical score covers the original opportunity.",
    dossier_file="../investigations/arrow-rs-sort-sliced/repro/REPORT.md",
    verify_file="../investigations/arrow-rs-sort-sliced/downstream/REPORT.md",
)

summary_md = """
**Recommendation.** Start with Apache Arrow Rust. The [List and LargeList change](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md) is ready for owner review. Hold the wider patch because it slows some unsliced ListViews. Calcite is the complementary track. Work on DataFusion requires specific owner direction under decision D5.

**Why this one first.** The defect is reproducible, the patch is small, and maintainers have accepted similar fixes. The benefit depends on applications sorting slices by one list key. The leading scores are close (56, 53, 51, 50, 50), so the ecosystem decision also matters.
"""

top3_md = """
1. **Arrow Rust sliced-list sort** is at **{readiness}**. Review [the evidence and next steps](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md).
2. **CALCITE-7903** has a diagnosis and two experimental patches. Recheck release and issue status after Arrow enters review. The proposed first contact is a short measurement report from the owner.
3. **Arrow Rust dictionary sort** needs rework. Compaction can lose on wide values. If the list change merges, evaluate [the masking experiment](../investigations/arrow-rs-sort-sliced/dict/review/) on presorted integers, Boolean values and tiny arrays before choosing a threshold.

The datasets formatter lead and four other Arrow findings remain in reserve.
""".format(readiness=READINESS)

json.dump(
    dict(
        updated_utc=UPDATED, readiness=READINESS,
        effort_short="Owner review and rerun pending",
        next_investigation="Before posting, repeat the duplicate search, rebase on main, recheck #12823 and #12434 and rerun the selected benchmarks. Revisit ListView separately.",
        lead_note="The original lead applied the same scale as the dossier reviewers. This item had a separate reproduction, two implementations and adversarial review. The December 27–28 follow-up is a single Codex verification pass. See `../reviews/arrow-rs-sort-sliced/`.",
        summary_md=summary_md, top3_md=top3_md, entry=entry,
    ),
    open(os.path.join(HERE, "arrow-rs-sort-entry.json"), "w"), indent=1,
)
print("wrote arrow-rs-sort-entry.json")
