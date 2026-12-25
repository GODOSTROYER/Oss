# Dossier: arrow-rs-parquet-dict

apache/arrow-rs #11303 (dictionary page decode copies and validates everything) and #10694 (large distinct binaries about 2x slower than parquet-cpp).
Checked 2026-12-24 22:47 to 23:52 UTC. Measurements finished 2026-12-25 00:00 UTC.
Upstream commit: `7b381758240021becd5c37aa543eca807419b77a` (main, 2026-12-24, parquet 60.3.0, rustc 1.100.1).

Labels: VERIFIED (fetched or read this session), MEASURED (run this session), INFERRED, HYPOTHESIS, UNVERIFIED.
GitHub pages were read through WebFetch, which summarizes. Quotes below are the ones it returned as quotes.

## Verdict

- **The problem is real and both issues share one cause.** `set_dict` copies the whole dictionary page into a second buffer. This session's measurements answer #10694's open question.
- **#11303 is "ask first".** Its reporter, zhuqi-lucas, closes with "Happy to work on this." He is a regular with 37 PRs here. No PR or public branch of his addresses it.
- **#10694 is open for work.** Its reporter asked a question, made no offer to implement, and closed his only fix attempt.
- **Best first contribution:** a comment on #10694 with the attribution, then a BINARY-only change. It needs no decision on UTF-8 semantics.
- **The string half is harder than it looks.** Every simple rule tried here regressed some full scan by 16-42%.
- **DataFusion by default does not use this path.** It reads strings as views, through a different reader that has its own version of the sparse-read cost. That limits the impact claim.

## 1. Status today

| | #11303 | #10694 |
|---|---|---|
| State | open | open |
| Opened | 2026-09-30, zhuqi-lucas | 2026-08-15, AarryaSaraf |
| Assignee | none | none |
| Comments | none | none |
| Labels, linked PRs | none | none (body cites #10690) |
| "Willingness to contribute" field | absent from the page | absent from the page |
| What the reporter says | "Happy to work on this." (last line) | "We found one contributing cause and have a patch for it"; "which is why we are filing this rather than just sending the patch"; asks "Is there a known reason the dictionary gather path would be ~2x parquet-cpp on large distinct values" |

All VERIFIED. The form does have a willingness dropdown (`.github/ISSUE_TEMPLATE/feature_request.yml`), but neither issue shows an answer. So the AGENTS.md rule that treats "I plan to contribute ... independently" as an assignment does not literally apply. "Happy to work on this" is still a signal that calls for coordination.

**Searches (VERIFIED):**
- `is:pr 11303`: only #11381.
- `is:pr extend_from_dictionary`: #12046, #10691, #10690.
- `is:pr dictionary parquet` (first 25 of 425), `is:pr lazy dictionary` (25 of 33), `label:parquet byte array perf` (25 of 38), open PRs naming `byte_array`/`byte_view_array` (11): nothing that implements this.
- PRs by zhuqi-lucas (latest 25 of 37): nothing after #11532 (Oct 13), which reports decompression metrics. PRs by AarryaSaraf: two, both listed here.
- zhuqi-lucas's fork branches (first page): `lazy-dict-skip` (that is #11168) and no newer dictionary branch.
- Commit history of `byte_array.rs` and `offset_buffer.rs`: no indirect fix. Latest functional commits are #11144 (Nov 23), #12215 (Nov 13), #12179 and #12177 (Nov 12).

**Earlier attempts (VERIFIED):**

| PR | What it did | Why it ended |
|---|---|---|
| #11381 mikamikasuki, Oct 5-6 | kept the page as `Bytes`, copied and validated on reference; no benchmarks | closed by Jefffrey "pending a response to" a question on #11366 about the author's volume (184 PRs in 138 repositories). No technical review |
| #10690 AarryaSaraf, Aug 14-19 | reserved `values` from the average length | closed by its author with no reason given. etseidl: "so far not seeing much of an improvement". Bot on large values: 4% slower in one run, 4% faster in the other |
| #12046 viirya, Nov 3-10 | unsafe 16-byte chunk copies in the gather loop | closed by its author: each review found another regression and Linux gains were small. Its issue #12045 is closed as not planned |
| #11168 zhuqi-lucas, merged Oct 15 | defers the dictionary when a whole chunk is skipped | merged, approved by etseidl and alamb. #11303 is the remainder: "as soon as one row is needed, the full dictionary cost returns" |

**Open PRs that could conflict (VERIFIED):**
- #12481 (Mola-maker) rejects dictionary pages declaring more values than their bytes hold. It has tests on the three byte-array dictionary decoders, so expect a conflict around `set_dict`. alamb commented Dec 8; still open.
- #12019 (hhhizzz) splits oversized Utf8/Binary batches. Same area, no named overlap.

## 2. Policy

VERIFIED from the clone at the pinned commit.

- `AGENTS.md`, "Issue Ownership" (https://github.com/apache/arrow-rs/blob/main/AGENTS.md): "Before starting work on an issue, check its current GitHub assignees."; "If another contributor is working on an unassigned issue, ask the user to coordinate with them before proceeding."; "If ownership cannot be verified, stop before starting work"; "Recheck the issue's assignees immediately before submitting a pull request."
- `CONTRIBUTING.md` (https://github.com/apache/arrow-rs/blob/main/CONTRIBUTING.md): the single-word comment `take` assigns an issue. "users without write access are limited to **3 open, non-draft PRs** at a time."
- `CONTRIBUTING.md`, "AI Generated Submissions": "Only submit a PR if you are able to debug and own the changes yourself - review all generated code to understand every detail"; "Be upfront about AI usage and summarise what was AI-generated".
- The PR template has an "AI usage disclosure" section.
- Performance PRs (`AGENTS.md`): name the benchmarks, say which part produces the gain, cover predictable and random input, "Name the inputs that get slower", and put new benchmarks in the first commit. `unsafe` needs a measured gain and Miri.
- The Arrow project guide (https://arrow.apache.org/docs/dev/developers/overview.html) also says, as summarized by WebFetch, that mostly AI-generated PRs with little author engagement may be closed unreviewed.
- Enforcement is active: #11366 and #11808. alamb labels accounts with PRs in more than 20 repositories in a month and ranks them lower. Jefffrey (Dec 9) is closing drive-by AI PRs.

**Policy class:** disclosure required, with an ownership test. No exclusion.

**First public step (the human, personally):**
1. Reproduce the table in section 3.2 and be able to explain it.
2. Post it on #10694 in their own words, with AI use disclosed.
3. Ask zhuqi-lucas on #11303 whether he has started, and propose to split the work (BINARY first).
4. Comment `take` on #10694 only after that. Do not `take` #11303 without his answer.

**An assistant may** help analyse, draft code and run benchmarks. **It may not** post, claim, or answer reviewers, and the human must be able to defend every line.

## 3. Reproduction

Scripts, raw output and commands: `/home/user/Oss/oss-engineering/investigations/arrow-rs-parquet-dict/` (see README.md).

Method: `main` is compared with a prototype in one binary (`prototype.patch`, an experiment only). Files are in memory, one thread, features `snap,zstd,simdutf8`, glibc malloc.

**Noise:** the machine had 4 vCPU at load 12-21 throughout. Times are per-thread CPU time and still move by tens of percent. A null control on criterion (same `main` binary run twice) gave 124 ms and 77 ms. Trust allocation, peak, page-fault and instruction counts first.

Prototype variants:

| Name | Behaviour |
|---|---|
| eager | same work as `main` (control) |
| nocopy | validates every value up front, gathers from the page |
| lazy | validates only gathered output, never switches |
| adaptive | lazy until gathered bytes exceed the page, then decodes as `main` does |
| hybrid | lazy until a quarter of the page, then validates in place (average value 64 B or more) or decodes |

### 3.1 Sparse reads, #11303 (MEASURED)

String column, page index loaded, rows picked at random. Minimum CPU microseconds of 200 reads; `alloc` is exact.

| Dictionary | Codec | Rows read | main | adaptive | Change | alloc main | alloc adaptive |
|---|---|---|---|---|---|---|---|
| 50k x 16 B (1.0 MB, about the default limit) | none | 2 of 1M | 276 | 119 | -57% | 1.24 MB | 0.24 MB |
| same | snappy | 2 | 1102 | 547 | -50% | 2.33 MB | 1.33 MB |
| same | zstd | 2 | 1652 | 820 | -50% | 2.33 MB | 1.33 MB |
| same | none | 10,000 | 2159 | 1444 | -33% | 1.80 MB | 0.80 MB |
| 100k x 64 B (6.8 MB) | none | 2 | 1157 | 693 | -40% | 7.24 MB | 0.45 MB |
| same | zstd | 100 | 9419 | 5175 | -45% | 16.1 MB | 9.3 MB |
| 20k x 1 KiB (20.6 MB) | none | 2 of 200k | 6171 | 586 | -91% | 20.7 MB | 0.13 MB |

Instructions per read for 2 rows (deterministic): 3.46M to 1.16M uncompressed (-66%), 12.53M to 10.23M with zstd (-18%). Decompression dominates the second case and cannot be avoided.

**Share of CPU inside `set_dict` on `main`** (`perf`, inclusive, whole process):

| Case | Share |
|---|---|
| 50k x 16 B, uncompressed, 2 rows | 87% |
| 20k x 1 KiB, uncompressed, 100 rows | 96% (memcpy 52%, UTF-8 validation 40%) |
| 50k x 16 B, zstd, 2 rows | 31% |
| 100k x 64 B, zstd, 100 rows | 34% |
| 1k x 12 B, full scan of 1M rows | 0.15% |

**View arrays are affected too.** On `main`, 2 rows from the 100k x 64 B file cost 1108 us as `Utf8View` against 1157 us as `Utf8`. The view reader keeps the page but still validates and builds every view. #11303 names only `byte_array.rs`.

### 3.2 Large distinct binaries, #10694 (MEASURED)

1024 values x 256 KiB, written by pyarrow 27.0.0 with default settings apart from the codec and `write_page_index=True`. Minimum CPU milliseconds of 9 reads.

| Reader | Codec | Batch | CPU ms | Peak bytes | Bytes allocated | Minor faults |
|---|---|---|---|---|---|---|
| parquet-cpp, mimalloc | none | - | 129 | 537M | - | 0 |
| parquet-cpp, system malloc | none | - | 288 | 537M | - | 48,225 |
| **arrow-rs main** | none | 1024 | **228** | 537M | 805M | 33,565 |
| main + reserve (as #10690) | none | 1024 | 224 | 537M | 537M | 33,545 |
| **gather from page** | none | 1024 | **111** | 268M | 537M | 16,799 |
| main | none | 64 | 154 | 285M | 801M | 16,772 |
| gather from page | none | 64 | 33 | 17M | 533M | 0 |
| parquet-cpp, mimalloc | snappy | - | 169 | 805M | - | 0 |
| main | snappy | 1024 | 323 | 537M | 1074M | 50,344 |
| gather from page | snappy | 1024 | 249 | 537M | 805M | 33,569 |
| main | snappy | 64 | 284 | 537M | 1070M | 33,548 |
| gather from page | snappy | 64 | 160 | 285M | 801M | 16,776 |

What this shows:
- **The gap reproduces.** Ratio to parquet-cpp: 1.77 uncompressed, 1.91 snappy (the issue reports 1.98).
- **The extra dictionary copy is the largest single cause.** Removing it brings the ratios to 0.86 and 1.47.
- **Reserving does not help here.** It cuts allocated bytes but not page faults or time. glibc grows large blocks with `mremap`, without copying (INFERRED), which fits what etseidl saw on #10690.
- **Much of the rest is page faults, that is, the allocator.** With glibc told to keep freed memory, `main` falls from 228 to 86 ms and the prototype from 111 to 45 ms. For snappy, 198 and 119 ms. parquet-cpp with system malloc is slower than `main`.
- **Views already avoid it.** `BinaryView` reads the uncompressed file in 17 us with no payload copy.

The project's own benchmark, `arrow_array_reader/BinaryArray/dictionary encoded, mandatory, no NULLs, large values`, five interleaved rounds: `main` 68-131 ms, control 77-112 ms, prototype 47-57 ms. The prototype was faster in every round, by 22-61%.

**Which files have this shape:** the arrow-rs writer stopped at a 1.0 MB dictionary (4 values) and fell back to PLAIN, so it does not produce it. pyarrow kept all 1024 values in the dictionary, presumably because it checks the limit once per write batch (INFERRED).

### 3.3 Inputs that get slower (MEASURED)

Seven interleaved runs, median of per-run minimum CPU, relative to `main`. The control column shows the noise.

| Full scan unless noted | control | adaptive | hybrid |
|---|---|---|---|
| 20k x 1 KiB, 200k rows | -11% | **+20%** | -18% |
| 100k x 64 B, zstd, 1M rows | +4% | **+16%** | +1% |
| 50k x 16 B distinct, 50k rows | +2% | -10% | **+42%** |
| 50k x 16 B, 1M rows | +0% | +1% | -4% |
| 50k x 16 B, zstd, 1M rows | +4% | +2% | +4% |
| 1k x 12 B, 1M rows | +2% | +1% | +3% |
| 50k x 16 B, zstd, 100 rows | +2% | -34% | -33% |

Instruction counts agree on direction: all-distinct 16 B strings go from 7.02M to 5.42M (adaptive) but 8.31M (hybrid). Pure `lazy`, the approach #11381 describes, costs +16% instructions on both full scans of 1M short strings (76.5M to 88.8M, and 75.2M to 87.0M). `nocopy` nearly doubles a sparse short-string read (3.46M to 6.84M), because validating each short value separately is expensive.

One artefact to ignore: `adaptive` shows 8.7% fewer instructions than `main` on the 1k x 12 B scan. The gather loop executes the same instructions; the difference is `realloc` relocation copies that depend on heap layout.

### 3.4 Tests with the prototype (MEASURED)

`adaptive` and `lazy`: parquet library tests filtered on `arrow`, 1045 pass once both data submodules are present (1041 plus 4 rerun), 1 ignored. Integration suite `tests/arrow_reader`: 162 pass, 1 ignored. No existing test covers an unreferenced invalid value. `hybrid` was added later and has **not** been tested.

## 4. Root cause

VERIFIED by reading the code at the pinned commit:

- `parquet/src/arrow/array_reader/byte_array.rs:214-222`: `set_dict` runs the PLAIN decoder with `usize::MAX` into a new `OffsetBuffer`.
- `byte_array.rs:390-417`: that decoder reserves the page size, copies each value (`try_push`, line 408), then validates the whole result (line 416).
- `parquet/src/arrow/buffer/offset_buffer.rs:74`: `extend_from_dictionary` copies each referenced value again, growing `values` without a reservation.
- `byte_array.rs:619-621`: the gather only needs a start and an end per value, which the page can supply. Value `i` ends 4 bytes before the start of value `i+1`.
- `parquet/src/arrow/array_reader/byte_view_array.rs:157`: the view reader validates and builds a view for every entry, without copying payloads.

**Confidence:** high for #11303, and high that the copy is the largest cause in #10694. Medium on the residual snappy gap, which looks like page faults on large buffers.

**What would falsify it:** the issue's original file read through `File` rather than memory, on the reporter's hardware, showing no gain; or a benchmark-bot run on the large-value case showing no gain.

## 5. Design options

| | Change | Benefit | Risk |
|---|---|---|---|
| **A minimal** | For columns that need no UTF-8 validation (BINARY, decimals), keep the page `Bytes` plus offsets and gather from it | #10694: -51% CPU uncompressed, -23% to -44% snappy; sparse binary reads. No semantic change | extra page lifetime; small binary full scans must be shown neutral |
| **B broader** | A, plus strings: validate gathered output first, then switch. Short values decode as today once gathered bytes pass the page size. Long values validate in place at about a quarter | sparse strings -33% to -91% | two thresholds to justify; unreferenced invalid UTF-8 no longer errors |
| **C architectural** | One lazy dictionary shared by the byte-array, view and dictionary readers, with materialization driven by the expected row count | reaches DataFusion's default path | touches a shared trait and several hot paths; needs maintainer design agreement |

**Recommendation: A first, as its own PR against #10694.** Offer B on #11303 only with zhuqi-lucas's agreement and a decision on validation. The combined rule in B is INFERRED from two variants measured separately; it has not been built.

## 6. Benchmark strategy

- **Existing:** `cargo bench -p parquet --bench arrow_reader -- "BinaryArray/dictionary encoded"`, including the large-value case from #10691. Repeat with `StringArray` and `StringViewArray` as guards.
- **New, in the first commit:** a `RowSelection` read over a dictionary near the 1 MiB default, at 2, 100 and 10,000 rows; and a full scan with 5-10 references per entry, which is where `adaptive` lost.
- **Report:** `critcmp` tables, which part gives the gain, random and constant-length values, and the inputs that get slower.
- **Bot:** only whitelisted users can start it (seen on #11910 and #12483). A maintainer has to trigger the aarch64 or amd64 run.
- **Memory:** `arrow_reader_peak_memory` exists and suits the peak-bytes claim.
- Run final numbers on a quiet machine. The ones here will not convince a reviewer.

## 7. Correctness

Invariants to keep:
- Every value placed in a `StringArray` is valid UTF-8 on its own. Checking only the concatenated output is not enough; each value's first byte must be checked too (`check_utf8_value_start`).
- Truncated or oversized length prefixes still fail in `set_dict`.
- Keys out of range return an error, including negative keys.
- `i32` offset overflow returns an error.
- An empty dictionary page (all-null column) reads zero values.

**Decision needed for B:** a file with invalid UTF-8 in an entry no row references would now read successfully. #11303 says it is "worth deciding deliberately". #11168 set a related precedent: corrupt dictionaries in chunks that are never read no longer error.

**Memory lifetime (HYPOTHESIS):** for uncompressed columns the page may be a slice of a larger buffer, so holding it could delay freeing that buffer in the push decoder.

Existing tests: `tests/arrow_reader/invalid_utf8.rs`, `test_binary_dictionary_rejects_invalid_utf8`, and the `byte_array.rs` unit tests. New tests needed: invalid referenced and unreferenced values, a character split across two entries, a switch in the middle of a page, nulls, truncated pages, and multiple row groups.

## 8. People and process

There is no CODEOWNERS file. etseidl and alamb approved the closest precedent (#11168); etseidl benchmarked #10690 and #12046; Rich-T-kid, mbutrovich, sunchao and Jefffrey also review or merge parquet work. All VERIFIED.

Sample of 8 recent PRs, chosen by topic, not at random (VERIFIED):

| PR | Opened | First human review | Outcome |
|---|---|---|---|
| #10690 | Aug 14 | Aug 18, Rich-T-kid | closed Aug 19 by author |
| #11144 | Sep 20 | Sep 26, kita-renji; alamb Nov 8 | merged Nov 23 |
| #11910 | Oct 25 | Oct 27, etseidl | merged Oct 28 |
| #11982 | Oct 29 | Oct 30, Rich-T-kid | merged Nov 7 |
| #12018 (author's first) | Nov 1 | Nov 6, mbutrovich | merged Dec 15 |
| #12483 | Nov 27 | Nov 27, azecevic000; alamb Dec 8 | merged Dec 12 |
| #12481 | Nov 27 | Nov 27, birkskyum; alamb Dec 8 | open |
| #12740 | Dec 16 | Dec 19, etseidl | merged Dec 23 |

Median time to a first human review is 2.5 days. A maintainer's first review can take weeks. Six of eight merged. The authors' standing beyond #12018 was not checked.

- No CLA or DCO step in the files read.
- CI runs on the contributor's fork.
- PR template: issue link, rationale, changes, tests, user-facing changes, AI disclosure.
- PRs go stale after 60 days without activity and close 7 days later.

## 9. Effort and relevance

- **Effort (human, INFERRED):** A takes 3-5 days including benchmarks and learning the reader. B adds 5-8 days. C is several weeks.
- **Hardware:** an ordinary x86-64 machine, preferably quiet. A maintainer's bot run covers other hardware.
- **Build cost here:** 5-20 minutes for the parquet bench binary with 2 jobs on the loaded machine.
- **GSoC:** low. No arrow-rs issue mentions GSoC (search returned 0). DataFusion did not apply in 2026, and its 2027 thread (apache/datafusion#28223) had no administrator, both per the first-wave report G-org-history.md. The work would support an application elsewhere in the Arrow ecosystem but is not a route itself.

## 10. Reasons it might be rejected

- zhuqi-lucas may already have code, or may want the work.
- Three PRs in this exact area closed unmerged since August. Reviewers will look for the regression, and for strings there is one.
- An outside account with AI assistance starts with little trust here.
- The headline gains need dictionaries that are large or barely used. At the 1 MiB default limit, a sparse read saves roughly 0.15-0.8 ms per column chunk.
- "Use view types" is a fair answer to #10694: views read that file with no payload copy.
- A maintainer may insist that invalid UTF-8 in the dictionary always fails, which rules out B.
- Two tuned thresholds may look like code fitted to a benchmark.

## Field-by-field

| Field | Content | Label |
|---|---|---|
| Repository | apache/arrow-rs, crate `parquet` | VERIFIED |
| Issues | https://github.com/apache/arrow-rs/issues/11303, https://github.com/apache/arrow-rs/issues/10694 | VERIFIED |
| Status | both open, unassigned, no comments | VERIFIED |
| Last checked | 2026-12-24 23:52 UTC | VERIFIED |
| Problem | the whole dictionary is copied and validated before any value is read | VERIFIED |
| User impact | sparse reads and large binaries into `StringArray`/`BinaryArray`/decimals. DataFusion defaults to views (`schema_force_view_types` default `true`), so it is mostly unaffected by the copy | VERIFIED; reach INFERRED |
| Source files | `array_reader/byte_array.rs`, `buffer/offset_buffer.rs`; `byte_view_array.rs` for C | VERIFIED |
| Existing implementation | eager PLAIN decode into `OffsetBuffer`, then a second copy per reference | VERIFIED |
| Root cause | section 4 | VERIFIED and MEASURED |
| Proposed investigation | rerun on a quiet machine; test small-binary full scans; build the combined rule | - |
| Implementation | option A, then B with agreement | INFERRED |
| Benchmarks | section 6 | - |
| Correctness risks | section 7 | VERIFIED, one HYPOTHESIS |
| Effort, hardware | A 3-5 days; ordinary x86-64 | INFERRED |
| Maintainer activity | etseidl and alamb on the closest precedent | VERIFIED |
| Related PRs | #11381, #10690, #10691, #12046, #11168, #12481, #12019 | VERIFIED |
| Competing work | no open PR; interest stated by zhuqi-lucas | VERIFIED |
| Contribution rules, AI policy | section 2 | VERIFIED |
| GSoC | none for this repository | VERIFIED (search); DataFusion facts from first wave |
| Confidence | high on cause and measurement direction; medium on acceptance | - |

## Proposed score

| Criterion | Score | Max | Reason |
|---|---|---|---|
| Production impact | 9 | 18 | default for `StringArray`/`BinaryArray`, but needs large or sparsely read dictionaries, and DataFusion defaults to views |
| Measured benefit | 12 | 15 | 2x on #10694, up to 10x on sparse reads; shared-machine numbers |
| Technical depth | 7 | 12 | adaptive validation and allocator behaviour, in a small area |
| Maintainer demand | 5 | 12 | filed by a regular; no maintainer comment on either issue |
| Reproducibility | 9 | 10 | reproduced with counts; timings noisy |
| Feasibility | 9 | 10 | no special hardware |
| Long-term ownership | 5 | 8 | leads to the view and dictionary readers |
| GSoC | 2 | 7 | no route for this repository |
| Portfolio | 4 | 5 | clear explanation of an unexplained gap |
| Reviewability | 2 | 3 | A is small; B is not |
| **Subtotal** | **64** | 100 | |
| Penalty: stated interest by zhuqi-lucas on #11303 | -5 | | not active work as far as visible |
| Penalty: no maintainer has spoken | -3 | | |
| Penalty: UTF-8 behaviour undecided (B only) | -2 | | |
| **Total** | **54** | | |

## Corrections to the first-wave report

- It called the link between the issues INFERRED. It is now MEASURED.
- It said #10690 was closed "for lack of gain". Its author gave no reason; etseidl had just reported little improvement.
- It described small-string regressions as the risk. The regressions measured here are on long strings with few repeats, or on all-distinct short strings, depending on the rule.

## Not done

- Option A as a clean patch, and small-value BINARY full scans end to end (only the criterion case, which is too noisy).
- Any change to the view reader.
- Reading through `File`, or aarch64.
- Comparing output values between `main` and the prototype beyond the test suites.
- Whether zhuqi-lucas has private work in progress.
