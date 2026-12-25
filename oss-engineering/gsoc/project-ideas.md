# GSoC 2027 project themes: briefs for the owner's own thinking

Written 2026-12-25 (UTC).

> **These are not proposals and contain no proposal text.** Google's FAQ says: "Do not Use AI to write your proposal, it's very obvious when you do and many mentors will reject it immediately." It also says: "If your proposal relies heavily on AI-generated code or ideas, it may be rejected." (https://developers.google.com/open-source/gsoc/faq)
>
> These briefs were prepared with AI assistance. Do not copy or paraphrase sentences from them. Use them to decide what to study. Then reproduce the evidence, form your own view of the problem, discuss it with the project, and write the proposal yourself.

## How to read this file

- **Nobody listed as a possible mentor has been asked or has agreed.** Names are people who reviewed, reported or mentored closely related work. That is a reason to think of them, not a commitment. Do not contact them privately. Ask on the project's public list.
- **Host certainty** is our judgement (*inferred*) from `gsoc/organizations.md`, `research/raw/G-org-history.md` and the threads cited in `gsoc/preparation-roadmap.md`. No organisation is confirmed for 2027 before February 18.
- **Sizes** use the FAQ's definitions: about 90 hours (small), 175 (medium), 350 (large). Which size fits a theme is our estimate, unless a source is given.
- **Timings in our evidence are indicative.** They were taken on a shared, busy 4-vCPU machine. Allocated bytes, planner node counts and instruction counts are the stronger evidence.
- **The code will change before May.** Recheck every theme after February 18.

## Overview

| # | Theme | Host | Host certainty | Size (estimate) | Our evidence | Suggested use |
|---|---|---|---|---|---|---|
| 1 | Kernel cost that follows the slice, not the parent (arrow-rs) | ASF: Arrow, or DataFusion | Low until a mentor agrees | 175 or 350 | Strong | **Primary** |
| 2 | Parquet dictionary decoding (arrow-rs `parquet`) | ASF: Arrow, or DataFusion | Low | 175 | Strong, with known regressions | Only if the reporter agrees |
| 3 | Top-down planner memo growth (Calcite) | ASF: Calcite | Low; no precedent | 175 | Strong, but synthetic | Alternative if a mentor appears |
| 4 | Iceberg read path: CPU work off the I/O runtime (iceberg-rust) | ASF: Iceberg | Medium-low; precedent is in Java | 175 | Code reading only | Alternative host for slot 1 |
| 5 | Performance regression tracking with deterministic metrics | ASF: DataFusion or Arrow | Low to medium | 175 to 350 | Moderate | Combine its first part with theme 1 |
| 6 | Run-end encoded arrays: remove non-linear costs (arrow-rs) | ASF: Arrow | Low | 90 | Moderate, one case | Small reserve topic |
| 7 | MariaDB engine performance (from its own list) | MariaDB | Medium | 175 or 350, depending on the idea (its 2026 page) | None of our own | **Fallback** |

**Recommendation.** Study theme 1 first, together with the measurement part of theme 5. Keep theme 7 as the fallback, because it does not depend on Arrow or the ASF. Reasons and decision dates are in `gsoc/preparation-roadmap.md`, section 5.

---

## Theme 1. Kernel cost that follows the slice, not the parent

**Problem.** Slicing an Arrow array is cheap, but some kernels still process the parent's whole child array or whole dictionary for each slice. Work done in many small slices then costs many times more than the same work done once. Maintainers have fixed this kernel by kernel. We found no written rule or shared test that would catch the next case.

**Evidence we hold**

| Item | Result | File |
|---|---|---|
| Sort of List / ListView in 128 slices | 91.7x the bytes of one unsliced sort | `research/raw/C-arrow-rs-hunt.md`, finding 1 |
| Sort of Dictionary in 128 slices | 60.3x. On a real Parquet file with 40,000 distinct values, 6.6x slower than plain strings. With 1,000 distinct values the dictionary is faster. | same |
| `concat` of ListView, 128 slices | 57x the bytes of the 2-slice case, and the output keeps the excess | same, finding 2 |
| `RowConverter` on dense unions, 128 slices | 59.5x | same, finding 4 |
| `LIKE` with a constant on a large dictionary | 2.8x slower than plain strings at 40,000 distinct values. Partly a deliberate design. | same, finding 5 |
| Design for the first fix | Rank only the visible range | `investigations/arrow-rs-sort-sliced/DESIGN.md` |

Similar problems were already accepted and fixed: #7993 / #7996 (lists in `RowConverter`), #11901 / #12043 (dictionaries in `RowConverter`), #11885 / #12008 (dictionary `concat`).

**What could fill 12 weeks**
- A test harness that runs each kernel on one array and on many slices, and checks that allocated bytes stay in proportion.
- A survey of the crates we did not review: arrow-csv, arrow-avro, arrow-flight encoding, parquet-variant-compute, and parts of `coalesce` and `partition`.
- A measured rule for choosing between three remedies: restrict to the visible range, gather the referenced values, or call the new `minify` kernel (#12184, in the main branch since December 23).
- The remaining fixes, one small pull request each.

**Host and possible mentors**
- *Arrow:* low certainty. An Arrow maintainer said in February 2026 that Arrow had not taken part in earlier years and that he did not think it was planning to ([message](https://lists.apache.org/thread/722m8w7x8c8zxrxvd2o3mym840yc3v9z)).
- *DataFusion:* it uses these kernels, but its 2027 participation is undecided (#28223).
- *Jay Zhan (jayzhan211)* has the closest record. He reported #11901, reviewed and merged #12008, and co-mentored a DataFusion project in GSoC 2025.
- *Andrew Lamb* also mentored in 2025, but had no capacity to run the programme in 2026.
- *Rich-T-kid* wrote #12008 and #12043. He appears to be Richard Baah, an Arrow committer since October 2026 (*inferred* from matching comments).

**Prerequisites.** Solid Rust; Arrow memory layout (offsets, views, dictionaries, run-end encoding); criterion benchmarks; allocation counting.

**Size.** 175 hours for the harness, the survey and a few fixes. 350 if the regression tracking of theme 5 is included.

**Risks**
- By May most known cases may be fixed, by you or by others. The project must stand on the harness, the survey and the rule, not on today's list.
- adriangb is active on `minify`, ListView and inter-process encoding (#12182 to #12186). Coordinate with him.
- A reviewer may answer "call `minify` first".
- Real-world impact is not shown everywhere. We expect only a small effect on DataFusion's normal `ORDER BY`, and have not measured it.
- Review capacity is short.

**Before proposing it**
- [ ] Take the sort fix through a full review.
- [ ] Reproduce at least two more findings yourself.
- [ ] Find one realistic workload where the cost is visible end to end.
- [ ] Ask on an issue whether maintainers would want a shared check for this kind of cost.
- [ ] Sketch the harness alone and test it on one kernel that is fine and one that is not.

---

## Theme 2. Parquet dictionary decoding

**Problem.** For strings and binaries, the reader copies the whole dictionary page into a second buffer before it reads any value. A read that needs two rows pays for the whole dictionary. The view-type reader avoids the copy but still validates and builds an entry for every value.

**Evidence we hold** (`research/dossiers/arrow-rs-parquet-dict.md`; the corrections in `arrow-rs-parquet-dict.verify.md` win)

| Item | Result |
|---|---|
| Reading 2 of 1M rows, 50k values of 16 bytes, uncompressed | CPU time roughly halved in a prototype; instructions down about 64-66% |
| Large binaries with the issue's own setting (snappy) | 23-30% less CPU time |
| **Regression** | Full scans of small binary values became about 15% slower with the simple design |
| Correction | Much of the "2x slower than the C++ reader" gap is the memory allocator. Do not present the copy as the single cause. |

**What could fill 12 weeks.** One lazy dictionary shared by the byte-array, view and dictionary readers, which decides how much to decode from the expected number of rows. The dossier calls this option C and estimates several weeks.

**Host and possible mentors**
- Same host situation as theme 1.
- *Ed Seidl (etseidl)* and *Andrew Lamb (alamb)* approved the closest earlier change, #11168.
- *zhuqi-lucas* reported #11303 and wrote "Happy to work on this." (rechecked 2026-12-25: open, unassigned, no comments, no linked pull request).

**Prerequisites.** Rust; the Parquet page and encoding format; UTF-8 validation rules; careful benchmarking of hot loops.

**Size.** 175 hours. More only if the maintainers agree to the shared design.

**Risks**
- **It may not be available.** The reporter's offer covers the core design.
- Three pull requests in this area closed unmerged since August, two of them after benchmarks showed regressions or little gain.
- DataFusion reads strings as views by default, so the simple version helps it little.
- A decision is needed on whether invalid text in values nobody reads should still be an error.

**Before proposing it**
- [ ] Ask zhuqi-lucas on #11303 whether he has started. If he wants it, choose another theme or offer to review.
- [ ] Rerun the small-value scans on a quiet machine.
- [ ] Get a maintainer's view on option C before planning around it.

---

## Theme 3. Top-down planner memo growth in Calcite

**Problem.** With top-down planning and join reordering both switched on, one merge-join rule makes the planner's search table grow far beyond what the query needs. The planner builds redundant sorts and keeps passing on orders that nobody can use. The final plan is almost the same.

**Evidence we hold** (`research/dossiers/calcite-7903.md` and `.verify.md`; `investigations/calcite-7903/`)

| Item | Result |
|---|---|
| Four-table join on current main | 80,812 search nodes, against 1,757 without the rule |
| With two throw-away prototype patches | 2,687 nodes, same plan cost. Total CPU about 2.8x lower in the independent rerun. |
| Attempt to break the wider fix | 30 planning runs, no worse plan found. Some plans do change where two options cost the same. |

**What could fill 12 weeks**
- JMH benchmarks for join planning, which appear to be missing.
- The two fixes, as separate changes.
- Memory figures on TPC-H and TPC-DS queries.
- Then a look at two older open issues in the same area, CALCITE-5991 and CALCITE-4920. Both have assignees, so ask first.

**Host and possible mentors**
- Low certainty. We found no Calcite GSoC ticket or project in 2024-2026, and no GSoC message on its dev list in the last three years.
- *Konstantin Orlov* gave the only substantive review of the last large change to this driver (#5344).
- *Julian Hyde* asked for this problem to be logged. That is interest in the report, not in mentoring.

**Prerequisites.** Java; cost-based query optimisation (Cascades-style search, physical properties); patience with a large codebase.

**Size.** 175 hours. A redesign of how orders are requested would take months, and similar work has been stalled since 2021.

**Risks**
- Needs two settings that are off by default, so few users are affected.
- The worst slowness was already removed by CALCITE-4542.
- Very few people can review it.
- All evidence comes from invented join shapes.
- The community reacted strongly in September 2026 to many quick, AI-written performance tickets. One maintainer objected to evidence taken from "one extremely narrow benchmark".

**Before proposing it**
- [ ] Post one short comment on CALCITE-7903 in your own words and wait for an answer.
- [ ] Open no pull request in this area until 1.43.0 is released.
- [ ] Measure at least a few TPC-DS queries.
- [ ] Without a positive maintainer reply by mid-February, treat this as a normal contribution, not a GSoC theme.

---

## Theme 4. Iceberg read path: CPU work off the I/O runtime

**Problem.** `iceberg-rust` can use separate thread pools for network requests and for computation. Parts of the reader still decode Parquet footers, page indexes and delete files on the network pool. Heavy decoding can then delay storage requests.

**Evidence we hold** (`research/raw/A-table-formats-storage.md`, section 3.2)
- The code paths were read and confirmed at commit 8fde49e. **We have not built or measured anything.** The effect on real reads is unknown.
- Issue #3589 is open and unassigned (rechecked 2026-12-25). The reporter's two draft pull requests were closed for inactivity, not on merit. Both state that no throughput benchmark was run.
- The project's first-quarter 2027 roadmap (#3984) mentions this area under performance, with no owner. It suggests agreeing on one or two areas to focus on.

**What could fill 12 weeks**
- A benchmark with controlled storage delay that shows whether decoding harms request latency.
- Moving the decoding steps one by one, starting with delete files.
- Checking that single-pool users see no slowdown.
- Further read-path work chosen with the maintainers.

**Host and possible mentors**
- Medium-low certainty. Iceberg hosted the best ASF precedent in 2026, but in the Java project. We found no 2027 ticket or thread.
- *Matt Butrovich (mbutrovich)* wrote the roadmap and is also an Arrow committer.
- *Russell Spitzer* mentored the 2026 project, in Java.

**Prerequisites.** Rust; async runtimes (Tokio); Parquet metadata; Iceberg tables and delete files. Work on arrow-rs and parquet carries over directly.

**Size.** 175 hours. The core of #3589 is only 3-5 days for a benchmark plus the delete-file half, so the rest must come from an agreed list.

**Risks**
- The reporter, alexanderbianchi, said he would organise this work. Ask him first.
- The project is crowded: 188 open pull requests on December 24, and popular issues are taken within a day.
- A planned change to the file-format interface (#3958) may reshape the reader.
- A maintainer turned down a reader benchmark harness earlier, saying it was not a good time for it (#2558).
- **Do not take over the Java follow-up.** Parallel reading is listed as remaining work by the 2026 contributor, who says it is in progress and that he is staying.

**Before proposing it**
- [ ] Ask on #3589 whether help is wanted.
- [ ] Build the benchmark locally. If there is no measurable effect, drop the theme.
- [ ] Read the Iceberg AI rules: no generated replies to reviewers, and a `Generated-by` token in commits.

---

## Theme 5. Performance regression tracking with deterministic metrics

**Problem.** Arrow Rust and DataFusion have many benchmarks and a bot that compares a pull request with a baseline. We found no regular record of how performance changes over time. Timing noise is the hard part: a benchmark can move because unrelated code shifted in the binary.

**Evidence we hold**

| Item | Source |
|---|---|
| "Implement Continuous Monitoring of DataFusion Performance" was a DataFusion idea in 2025, sized 175-350 hours, mentors alamb and mertak-synnada. It is not among the two DataFusion projects that passed that year. | [2025 ideas page](https://datafusion.apache.org/contributor-guide/gsoc/gsoc_project_ideas_2025.html), `research/raw/G-org-history.md` |
| DataFusion #5504, "Run DataFusion benchmarks regularly and track performance history over time", is open, unassigned and labelled `help wanted`. alamb warned in August 2026 that "we may be chasing noise measurements". | [#5504](https://github.com/apache/datafusion/issues/5504), read 2026-12-25 |
| sdf-jkl is measuring how much code layout alone moves results | [arrow-rs #12861](https://github.com/apache/arrow-rs/pull/12861), read 2026-12-25 |
| The Variant epic asks for memory benchmarks "in a separate bench target". No claim seen. | [arrow-rs #11101](https://github.com/apache/arrow-rs/issues/11101) |
| In our own runs allocated bytes repeated exactly, while times moved by tens of percent | `research/raw/C-arrow-rs-hunt.md`, `research/dossiers/arrow-rs-base64.verify.md`, `research/dossiers/arrow-rs-parquet-dict.md` |

**What could fill 12 weeks**
1. Tests that count allocated bytes, and possibly instructions, for selected kernels. They can run on ordinary shared machines. The `parquet` crate already has two peak-memory benchmarks to learn from (`arrow_reader_peak_memory`, `arrow_writer_peak_memory`).
2. A history of results by commit, with a simple page.
3. Timing runs on one fixed machine, with clear rules for when a change counts as real.

Part 1 stands alone and fits theme 1. Parts 2 and 3 need hardware and someone to operate it.

**Host and possible mentors**
- DataFusion is the natural host, because the idea was on its own list. Its 2027 participation is undecided, and its AI policy requires you to lead the work personally.
- *Andrew Lamb* was a listed mentor in 2025.
- *adriangb* appears to operate the current benchmark bot (*inferred*: it posts as `adriangbot` and links to his `datafusion-benchmarking` repository).
- *sdf-jkl* works on noise and wrote the Variant epic.

**Prerequisites.** Rust; continuous integration; basic statistics; a little web work for part 2.

**Size.** 175-350 hours, from the 2025 idea page.

**Risks**
- **Active work exists.** vito1317 proposed a nightly runner and a change detector in July 2026, and Dandandan has an open draft pull request (#24562), inactive with merge conflicts since November. Ask both before planning.
- Who pays for and maintains the machine is unknown.
- Allocation counts miss CPU-only regressions.
- Tools that nobody maintains after the summer lose their value.

**Before proposing it**
- [ ] Read all of #5504 and the linked work.
- [ ] Ask what is missing, not whether your design is good.
- [ ] Consider the memory benchmark in #11101 as a first small contribution. Comment there before starting.
- [ ] Show with past commits that a byte-count test would have caught a real regression.

---

## Theme 6. Run-end encoded arrays: remove non-linear costs

**Problem.** Run-end encoding stores repeated values compactly. When such an array is built from many small pieces, the code searches from the first run each time. Doubling the rows makes it about four times slower.

**Evidence we hold** (`research/raw/C-arrow-rs-hunt.md`, finding 3)
- `zip` on 131,072 rows took 533 ms against 1.5 ms for a list array, and time grew 3.8-5.2x per doubling.
- At a normal batch of 8,192 rows it is only 1.7 ms.
- The cause was read in the code (`arrow-data/src/transform/run.rs`). A binary search should fix it.

**What could fill the time.** The single fix is a few days. A project would have to survey all kernels for this type, add benchmarks (we have not checked which exist) and fix what the survey finds. We have not done that survey.

**Host and possible mentors.** Same as theme 1. We have no evidence of a likely mentor.

**Prerequisites.** Rust; the run-end encoded layout; algorithm analysis.

**Size.** 90 hours. The evidence does not support more.

**Risks**
- Few users: this type is rare in DataFusion's paths.
- Two open pull requests touch nearby code (#12506, #12852).
- Too thin alone. It may fit better inside theme 1.

**Before proposing it**
- [ ] Contribute the single fix as ordinary work.
- [ ] Survey the kernels. If fewer than three more real problems appear, merge this into theme 1.
- [ ] Find a user or project that depends on this type.

---

## Theme 7. MariaDB engine performance (fallback)

**Problem.** MariaDB publishes a list of server projects each year, with named mentors. Some are about query, index or replication performance. This theme is a way of choosing from that list in February, not an idea of our own.

**Evidence we hold**
- None of our own measurements. We have not built MariaDB.
- Its own organisation in 2024, 2025 and 2026, with 4, 6 and 8 passed projects (`research/raw/G-org-history.md`).
- These 2026 ideas do not match any passed project title, so they could return (*inferred*): MDEV-37591 (faster table lookup when replicas apply the binary log, 175 hours, mentor Brandon Nesterenko), MDEV-35862 (low-cost performance tables that work when `performance_schema` is off, 350 hours, mentor Sergei Golubchik) and MDEV-38992 (`TABLESAMPLE`, 350 hours, mentor Sergei Petrunia). Only the first is mainly performance work. [2026 page](https://mariadb.com/docs/general-resources/community/contributing-participating/google-summers-of-code/google-summer-of-code-2026). **Their current status is unknown:** the tracker blocked our automated read. Check each one by hand.
- Do not count on MDEV-33411 (`OPTIMIZE TABLE` for graph indexes). The passed 2026 project "Parallel HNSW Index Construction for MariaDB Vector Search" says in its abstract that it covers both `ALTER TABLE` and `OPTIMIZE TABLE` ([archive data](https://summerofcode.withgoogle.com/api/archive/programs/2026/projects/)).
- No 2027 page existed on 2026-12-25.

**Host and possible mentors.** Medium certainty: a steady record, but no 2027 confirmation. Mentors are named per idea.

**Prerequisites.** C++; building and debugging a large server; SQL execution basics. Whether you have these is unknown to us.

**Size.** Set per idea. Most 2026 ideas were 350 hours, a few were 175, and some 175-hour ones could be combined into 350.

**Risks**
- A second codebase takes time from the Arrow work.
- If you are not a student, contributions here probably count towards the "<10" across various packages (*inferred*).
- Contributors must be able to certify their right to the code under the MariaDB Contributor Agreement, including any AI-assisted parts ([AI policy](https://mariadb.org/?p=40507)).
- It adds little to the goal of becoming an Arrow committer.

**Before proposing it**
- [ ] Build the server and run its test suite once, by mid-February.
- [ ] After February 18, pick one listed idea and read its ticket and comments.
- [ ] Introduce yourself on Zulip or the developers list.
- [ ] Make one real bug-fix contribution, as the ideas page advises.
- [ ] If this is not going well by March 7, submit only the primary proposal.

---

## Considered and left out

| Topic | Why |
|---|---|
| DataFusion cardinality estimation and memory-drift testing | Raised for 2027 by another contributor on #28223. Do not take them over. |
| DataFusion spilling hash join (#24768) and memory-limited execution (#26711) | Good technical fit, and Jay Zhan listed both in the 2027 first-quarter roadmap discussion (#28297). Nothing is prepared here, because DataFusion's policy requires work you choose and direct yourself. We have not checked who is working on them. |
| arrow-rs base64 kernels | Usage appears low, and the reporter offered a fix (`research/dossiers/arrow-rs-base64.verify.md`) |
| Spark, Pinot, Ballista items | The skeptic reviews weakened all three, and we identified no GSoC mentor for any of them (`research/dossiers/*.verify.md`) |
| Polars, Ray, Vortex, delta-kernel, Hugging Face | No GSoC route found for 2024-2026 |

## Questions to answer before you choose

1. Can you explain the problem to an engineer in two minutes, without notes?
2. Have you reproduced the main number yourself, on your own machine?
3. Has a maintainer said in public that the problem matters?
4. Is anyone else working on it, and have you asked them?
5. If half the work is done by others before May, is there still a project?
6. What result would show that the idea is wrong, and can you test that in one week?
7. Which part of the idea is yours? The ASF gives points for originality, and you will be interviewed.

Checked on 2026-12-25 against the workspace sources.
