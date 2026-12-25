#!/usr/bin/env python3
"""Writes arrow-rs-sort-entry.json: the lead's entry for the selected contribution.

Every statement comes from investigations/arrow-rs-sort-sliced (reports by the
reproduction, landscape, downstream and implementation agents) or from the quiet-machine
benchmark run in benchmarks/raw-results/arrow-rs-sort-sliced. Edit READINESS when the
state of the work changes, then run:
    python3 make_sort_entry.py && python3 make_adjudication.py && python3 build_ranked.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
READINESS = sys.argv[1] if len(sys.argv) > 1 else "Benchmarks complete"
UPDATED = sys.argv[2] if len(sys.argv) > 2 else "2026-12-25 03:30"

SHA = "11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a"

entry = dict(
    id="arrow-rs-sort-sliced",
    repo="apache/arrow-rs",
    url=f"https://github.com/apache/arrow-rs/blob/{SHA}/arrow-ord/src/sort.rs#L564-L605 (no upstream issue exists; found by our own profiling)",
    title="`sort_to_indices` on a sliced List or ListView ranks the parent's whole child array",
    checked="2026-12-25",
    sha=SHA[:12],
    status="Unreported upstream. No issue or pull request describes it (25 tracker searches and one web search on 2026-12-25). Present on main at the pinned commit and in release 60.2.0.",
    availability="available",
    availability_evidence="Nobody can have claimed an issue that does not exist. Closest items: #7993 (same bug class in the row format, closed), #11359 (cast, merged), #7992 (open discussion of the `values()` trap; no fix for sort proposed). The one open pull request that touches `sort.rs`, #12823, edits `lexsort_to_indices` and merged cleanly with a trial edit of the list functions. Issue #12434 (convert the sort tests to rstest) could conflict with a new test if its pull request is reopened.",
    policy_class="disclosure_required",
    first_step="The owner reads and reruns the patch, then files the issue from their own account with the feature form and \"I plan to contribute to this feature independently\", then opens one pull request with the benchmark as the first commit and the AI usage section filled in. Agents do not post, comment or tag maintainers. Limit: three open non-draft pull requests for contributors without write access; fork CI must be enabled first.",
    problem="`sort_list` and `sort_list_view` rank `array.values()` before sorting the rows. Slicing a List, LargeList, ListView or LargeListView keeps the parent's whole child array, so sorting a slice sorts every child value of the parent: time and memory follow the parent's size, not the slice's.",
    user_impact="Anyone who sorts slices of a larger list batch by a single list key. Measured: a 4,096-row slice of a 262,144-row parent takes 34 to 41 ms before and 0.38 to 0.45 ms after; sorting 262,144 rows as 128 slices requests 2.70 GB from the allocator before and 29 MB after. In DataFusion 56 this is reached by `ORDER BY <list column>` or `PARTITION BY <list column>` with exactly one key, no LIMIT, over in-memory batches or Arrow IPC batches larger than the batch size, and by partial sorts on unbounded inputs. Scalar and string sorts, multi-key sorts, top-k and Parquet scans are not affected. How often real workloads sort by one list column is not known.",
    files="`arrow-ord/src/sort.rs` (`sort_list` line 564, `sort_list_view` line 584, `child_rank` line 662); `arrow-ord/src/rank.rs`; `arrow-array/src/array/list_array.rs:415` and `list_view_array.rs:387` (slice keeps the child); `arrow/benches/sort_kernel.rs`.",
    existing="`child_rank(array.values())` assigns every child element a rank with one sort of the child, then each row becomes a slice of ranks and the rows are sorted by comparing those slices. Introduced for lists by #4613 (release 46.0.0, 2023) and for list views by #9347 (release 58.0.0, 2026). FixedSizeList is unaffected because its `slice` slices the child.",
    reproduced="yes",
    evidence="Reproduced by an independent agent at the pinned commit and again on a quiet machine. Deterministic allocator counts for `List<Int64>` with 0 to 8 values per row: one 4,096-row slice of a 262,144-row parent requests 21,139,088 bytes, the same rows as a compact array 461,748. Sorting the parent in 1, 8, 32 and 128 slices requests 29 MB, 176 MB, 681 MB and 2,697 MB. Profile of the 32-slice case: 99.1% of samples inside `rank`. Raw data: `../benchmarks/raw-results/arrow-rs-sort-sliced/`, `../investigations/arrow-rs-sort-sliced/repro/`.",
    root_cause="`GenericListArray::slice` and `GenericListViewArray::slice` clone the whole child (`values: self.values.clone()`), and `sort_list` / `sort_list_view` pass `array.values()` to `child_rank` without narrowing it to the elements the rows reference. Ranking runs before `limit` is applied, so a limit does not help.",
    root_cause_confidence="high",
    fix_options="A. Rank only the child range the rows reference: `offsets[0]..offsets[len]` for lists; lowest start to highest end of the non-empty valid rows for list views. About 20 lines, no new API, no unsafe. Chosen.\nB. A plus masking the unused values inside the range for list views, which also speeds up the output of `take` and `filter`. Works, but adds a threshold and a special case. Kept as a possible follow-up.\nC. Compare rows directly with a comparator and drop ranking. Changes the performance of every list sort. Out of scope.",
    recommended="Option A, with the benchmarks as the first commit. Integrated and tested in a local worktree; diffs in `../implementation/arrow-rs-sort-sliced/`.",
    bench="Six criterion cases added to `arrow/benches/sort_kernel.rs`: a 4,096-row slice of a 262,144-row parent and the same rows as a compact array, for constant-length lists without nulls, random-length lists with nulls, and random-length list views with nulls. Baseline and candidate binaries were run alternately for ten rounds on an otherwise idle machine, swapping the order each round; every criterion estimate and raw sample is stored. Unsliced, tiny and `take`-shaped inputs were timed with a separate alternating harness, and allocator bytes were counted deterministically.",
    risks="Wrong range arithmetic gives wrong order or a panic; covered by one new test (sliced lists and list views, out-of-order and overlapping rows, empty rows whose offset is outside the range, null rows hiding values, all four option sets, with and without limit), by 11 deliberate breakages that the test catches, and by 1.6 million randomised comparisons against an independent oracle. A valid empty list-view row may have any offset, so it must not be rebased; this was the one trap found. List views that are not slices pay one extra pass over offsets and sizes (about 4.5% on the compact 4,096-row benchmark).",
    maintainers="No CODEOWNERS file. Recent approvals and merges in arrow-ord came from Jefffrey, alamb and Rich-T-kid; Dandandan comments on sort performance. Four fixes of the same class were merged in 2025 and 2026 (#7996, #11270, #11359, #11360). Maintainers are closing pull requests they take for unattended AI output, including some that disclosed AI use (#12615, #12791), and say they prioritise regular contributors (issue #11808).",
    related="#7996 (row format, sliced lists), #11359 (cast, same range rule in private helpers), #11360 (take), #11270 (concat), #12184 (`minify` kernel, merged 2026-12-23), #4613 and #9347 (introduced the code), #12823 (open, same file, different function), #12742 (merged 2026-12-18, unreleased: changes how DataFusion would size list slices).",
    effort="Agent work is done. For the owner: 2 to 4 days to read the patch until every line can be explained, rerun the tests and benchmarks, rewrite the issue and pull-request text in their own words, and answer review.",
    gsoc="Low. Apache Arrow had no GSoC project in 2024-2026 and a PMC member said in February 2026 that no Arrow implementation planned to take part. The value is for the committer path, not GSoC.",
    rejection="Narrow audience: one list sort key on sliced input. No maintainer has asked for it. A first-time contributor with AI-assisted work may be closed unread unless the owner clearly owns the text and the discussion. arrow-rs #12742 will, once released, make DataFusion copy most narrow list slices before sorting, which removes part of the downstream effect (inferred from the size formula, not run).",
    scores=dict(impact=6, benefit=12, depth=5, demand=5, reproducibility=10, feasibility=9, ownership=6, gsoc=1, portfolio=3, reviewability=3),
    penalties=[
        dict(reason="No maintainer has seen or asked for this; first-time contributor in a project that is closing suspected AI pull requests", points=-3),
        dict(reason="Compact list views get about 4.5% slower in the new benchmark", points=-1),
    ],
    confidence="high for the defect and the fix; low for how many users meet it",
    verdict="confirmed",
    competing="None found. Searches: 25 tracker queries on sort, rank, sliced list, list view and dictionary terms; all 246 open pull-request merge refs listed by changed file; one web search. GitHub Discussions and the mailing list were not searched.",
    corrections="The first design note indexed every list-view row with `offset - min`; the reproduction agent showed that a valid empty row can have an offset outside the range, which would underflow or panic. Fixed in the design and covered by the test.\nEarly timings from the research waves (for example 46 to 49 ms for the sliced case) were taken while other agents were building; the figures here come from the quiet-machine run.\nThe first-wave report suggested a DataFusion effect without measuring it. It has now been measured and is narrow: one list key, no LIMIT, sliced input.",
    dossier_file="../investigations/arrow-rs-sort-sliced/repro/REPORT.md",
    verify_file="../investigations/arrow-rs-sort-sliced/downstream/REPORT.md",
)

summary_md = """
**Recommendation.** Primary ecosystem: Apache Arrow Rust (arrow-rs), with Apache DataFusion as part of the same ecosystem only for work the owner personally directs. Complementary ecosystem: Apache Calcite. Long-term target: committer in Arrow Rust or DataFusion. First contribution: the arrow-rs fix below, which is implemented, tested and benchmarked locally and waits for the owner's review.

**Why this one first.** It is the only candidate that is unowned, permitted by the project's AI policy with disclosure, fully reproduced with deterministic evidence, small enough to review in one sitting, and of a kind the maintainers have merged four times before. Its weakness is reach: it matters only to code that sorts slices of list columns by a single key. The ranking below is close at the top (56, 53, 51, 50, 50), so the choice also rests on the ecosystem decision, not on three points of score.
"""

top3_md = """
1. **arrow-rs: sort of sliced lists** (this report's first entry). State: {readiness}. Next step is the owner's: read the patch, rerun it, and decide whether to file the issue. Package: `../implementation/arrow-rs-sort-sliced/`, `../pull-requests/arrow-rs-sort-sliced/`.
2. **CALCITE-7903** (top-down optimizer explores 3.6 times more with the default join rules). The analysis and two prototype patches exist; the right first move is a Jira comment with the measurements, asking which direction the maintainers prefer. Calcite has no AI restriction on file, but the same disclosure applies.
3. **arrow-rs: sort of dictionaries with many unused values.** A working prototype exists (`../investigations/arrow-rs-sort-sliced/dict/`): compact the dictionary when it has at least four values per row. It needs a threshold discussion and should follow the first pull request, not accompany it.

Held in reserve: huggingface/datasets formatters (score 51, available) and the four other arrow-rs findings from our own profiling.
""".format(readiness=READINESS)

json.dump(
    dict(
        updated_utc=UPDATED, readiness=READINESS,
        effort_short="Agent work done; 2-4 for the owner",
        next_investigation="None needed before submission. Before opening the pull request: repeat the duplicate search, rebase on main, and recheck #12823 and #12434. Open question for maintainers: whether the extra pass for list views is acceptable or list views should be left out.",
        lead_note="Scores are the lead's, set on the same scale the skeptic agents used for the other entries; this entry did not go through the same dossier-and-skeptic pair but through a dedicated reproduction, two independent implementations, a quiet-machine benchmark and an adversarial review (`../reviews/arrow-rs-sort-sliced/`).",
        summary_md=summary_md, top3_md=top3_md, entry=entry,
    ),
    open(os.path.join(HERE, "arrow-rs-sort-entry.json"), "w"), indent=1,
)
print("wrote arrow-rs-sort-entry.json")
