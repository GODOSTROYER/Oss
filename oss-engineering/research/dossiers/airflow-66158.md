# airflow-66158: quadratic newline scan in the Task SDK supervisor's socket reader

Last checked: 2026-12-24 22:46-23:00 UTC. Upstream pinned at `7e1891b9daf8131ab3ed29ee3f72fef916b64dd3`, which was still the head of `main` at 22:48 UTC.

Labels: **VERIFIED** (fetched this session), **MEASURED** (run by me), **INFERRED**, **HYPOTHESIS**, **UNVERIFIED**. GitHub pages were read through a summarising fetcher, so thread quotes are as returned by it. Repository files were read raw.

## 0. Bottom line

1. The quadratic scan is real and still on `main`. A 4 MiB line makes the supervisor scan 2.15 GB. (MEASURED, exact count)
2. **It is not why the issue's logs go missing.** I reproduced a loss that matches the reported symptom through the real triggerer code. A large last line lands in the triggerer's output instead of the trigger's file when the trigger is reported finished first. The scan fix does not change that. This is issue #78181, already claimed, with PR #79253 open and tested by a contributor.
3. What is left of #66158 is a small, safe scaling fix with narrow benefit. It roughly cuts supervisor CPU by two thirds for one 4-5 MiB line. It does nothing for ordinary lines.
4. **Do not make this the first Airflow contribution.** Of the three, the best first one is the masking half of #71721. It affects every task log line, and caching one function cut supervisor CPU per line by 42-54% in my harness.
5. Never write `closes: #66158` on a scan-only PR.

| | #66158 scan | #71721 masking | #69814 cached Dag |
|---|---|---|---|
| Who benefits | lines over ~1 MiB | every task log line | API server reads of the latest Dag |
| Benefit | 5 MiB line: 234 to 79 ms supervisor CPU (MEASURED) | 36.2 to 16.5-20.9 us per line (MEASURED) | 30.4 to 3.9 ms at 305 KB (author's figure, UNVERIFIED) |
| Maintainer signal | none | none on the fix; dabla cited the regression as motivation for benchmarks | ephraimbuddy: "Looks sound" |
| Prior PR | #71669, stale-closed Oct 7 | #75232, stale-closed Dec 10 | #69815, stale-closed **today** |
| Prior author | active in the same file | no open PRs | merged a PR on Nov 27, no reply to Nov 3 review |
| Proposed net score | 41 | 60 | 56 |
| Order | 3rd | **1st** | 2nd (1st if its author hands it over) |

## 1. Status today

**Issue #66158** (https://github.com/apache/airflow/issues/66158), VERIFIED:
- Open, no assignee, no linked PR. Opened 2026-04-30 by tirkarthi. Labels: area:Triggerer, area:logging, kind:bug, needs-triage. Version 3.1.8.
- "Willing to submit PR" was ticked, but tirkarthi said on May 2 that they are not working on it.
- Comments, all of them:

| Date | Who | Gist |
|---|---|---|
| May 2 | csrinivas2130 | Asks if anyone is working on it, offers analysis and a PR. None found. |
| May 2 | tirkarthi | Not working on it; not consistently reproducible |
| Jun 26 | mrvarmazyar | Consistent loss on 3.2.1 with KubernetesExecutor and GCS; not size-related |
| Jul 28 | PreethamSanji | Splits the thread into two bugs, names the rescan and the end-of-file fragment, plans a PR |

- PreethamSanji's PR list shows three merged PRs, all from July, none on this. The plan was not followed up.
- No maintainer has commented on the issue.

**PR searches** (VERIFIED):

| Search | Result |
|---|---|
| `66158` | 0 open, 1 closed (#71669) |
| `make_buffered_socket_reader` | 0 open, 6 closed |
| `is:open supervisor log socket buffer` | 3 open, none on the scan (#78617, #75297, #73816) |
| `trigger log finished lines lost triggerer` | 1 open, unrelated (#78603) |
| PRs by korex-f | 2 open, both supervisor/SDK work (#79420 draft, #79090) |
| PRs by PreethamSanji | 0 open |

**File history** (VERIFIED): the 30 newest commits to `supervisor.py` reach back to Oct 12. Only #76423 touched the reader. It clears the buffer after end of file. The scan is unchanged. Released 3.4.1 (task-sdk 1.4.1) has the same scan (compared by diff).

**Why PR #71669 died** (VERIFIED, https://github.com/apache/airflow/pull/71669):
- Author korex-f, opened Aug 16. Requested ashb, kaxil and amoghrajesh. None reviewed.
- One contributor, ColtenOuO, left suggestions. They were resolved.
- Marked stale Oct 2, closed by the bot Oct 7. Branch deleted Dec 4.
- **No reviewer objected to the idea.** It was silence.
- The diff (fetched from `refs/pull/71669/head`) mixes two changes: the scan cursor, and dropping unterminated JSON fragments at end of file. The second changes behaviour and gave reviewers more to decide.
- An early version also dropped task stdout at end of file. The author caught it and fixed it. A timing test was flaky and was removed.

**Related work that owns the actual log loss** (VERIFIED):
- #78181, "A finished trigger's last log lines sometimes go only to the triggerer's output, not to its log". Claimed by DevaanshKathuria with seanghaeli's agreement.
- #79253, open, ready since Dec 17. seanghaeli tested it in Breeze and approved. Code owners dstandish and hussein-awala have not reviewed.
- #78403, the earlier open attempt it builds on.
- #78937, seanghaeli's umbrella issue for lost trigger logs. It does not mention #66158.

**Availability: ask first.** Nobody holds the scan fix, but korex-f wrote a good version and is active in the same file.

## 2. Policy

**AI policy: disclosure required** (VERIFIED, `contributing-docs/05_pull_requests.rst`, https://github.com/apache/airflow/blob/main/contributing-docs/05_pull_requests.rst):
- "Generally, it's fine to use Gen-AI tools to help you create Pull Requests for Apache Airflow as long as you adhere to the following guidelines"
- "Ensure that you review and understand all code generated by Gen-AI tools before including it in your PR - do not blindly trust the generated code."
- "State in your PR description that you have used Gen-AI tools to assist in creating the PR."
- "Be prepared to explain and justify the use of Gen-AI tools if asked by project maintainers or reviewers."
- "Remember that the final responsibility for the code in your PR lies with you"
- "Blindly copy & pasting code from Gen-AI tools is detrimental ... Maintainers that spot such behaviours will have no choice but to close the related PRs."

`AGENTS.md`: "Never list an agent as a commit co-author." So strip any default `Co-Authored-By: Claude` trailer. The repo's PR drafting skill adds that anything an agent drafts for GitHub "must end with an attribution footer", whether or not a human reviewed it.

ASF rules (https://www.apache.org/legal/generative-tooling.html): tool terms must fit the Open Source Definition, and no unlicensed third-party material. A `Generated-by:` token is recommended.

**Claiming** (VERIFIED, `contributing-docs/04_how_to_contribute.rst`):
- "we do **not** assign issues to non-maintainers ... Please do not ask to be assigned; simply comment \"working on it\" and submit your PR."
- "Parallel Work is fine ... we will merge the best implementation"

**Limits:** 5 open PRs without write access (`32_open_pull_request_limit.rst`). Stale after 45 days, closed 5 days later (`.github/workflows/stale.yml`).

**Reviving someone else's closed PR:** I found no written rule for it. The rules above permit a new PR. Asking first is courtesy, not a requirement. (INFERRED)

**First public step the human must take:** comment on #71669, not the issue. Ask korex-f whether they plan to reopen the scan half, and offer to carry it with credit. Wait about a week, longer over the holidays. Then comment "working on it" on #66158 and open the PR.

**An AI assistant may** help investigate, draft and test, with disclosure. **It may not** be a commit co-author, and drafting does not authorise posting. The human must be able to defend every line.

## 3. Reproduction

Scripts and exact commands: `/home/user/Oss/oss-engineering/investigations/airflow-66158/README.md`. Python 3.13, structlog 26.1.0, msgspec 0.23.0. Upstream source runs from an overlay copy with dependencies from released 3.4.1 wheels. I did not use Breeze or run upstream's test suite.

Variants: **A** adds a scan cursor only. **B** walks the buffer by offset and reads 64 KiB at a time.

### 3.1 Exact counts (MEASURED, `count_ops.py`, no timing)

| Input | Variant | Reads | Bytes scanned | Bytes copied by slicing |
|---|---|---:|---:|---:|
| 1 line, 64 KiB | upstream | 17 | 557,056 | 131,072 |
| 1 line, 4 MiB | upstream | 1,025 | 2,149,580,800 | 8,388,608 |
| 1 line, 4 MiB | A | 1,025 | 4,194,304 | 8,388,608 |
| 1 line, 4 MiB | B | 65 | 4,194,304 | 8,388,608 |
| 1 line, 16 MiB | upstream | 4,097 | 34,368,126,976 | 33,554,432 |
| 1 line, 16 MiB | A | 4,097 | 16,777,216 | 33,554,432 |
| 100k lines, 200 B | upstream | 4,884 | 20,468,888 | 244,396,160 |
| 100k lines, 200 B | A | 4,884 | 20,000,000 | 244,396,160 |
| 100k lines, 200 B | A plus 64 KiB reads | 307 | 20,000,000 | **3,314,804,096** |
| 100k lines, 200 B | B | 307 | 20,000,000 | 40,029,240 |

- 4x the line gives 16x the scan: exponent 2.
- **Trap:** simply raising `buffer_size` to 64 KiB copies 13.6x more bytes for short lines, because the remainder is re-sliced after each line.

### 3.2 Supervisor CPU through the real triggerer loop (MEASURED, indicative)

`e2e_triggerer.py` uses the real `TriggerRunnerSupervisor._service_subprocess`, JSON decode, processor chain and log file. A forked child writes the lines. Best of 5. Load average was 8-15 on 4 vCPUs, so treat differences under about 20% as noise.

| Input | Upstream | A | B | Cost outside the reader | Loop passes, upstream / B |
|---|---:|---:|---:|---:|---|
| 1 x 256 KiB | 5.7 ms | 4.9 | 3.4 | ~2.5 | 66 / 6 |
| 1 x 1 MiB | 18.8 ms | 16.0 | 11.7 | ~8 | 258 / 18 |
| 1 x 4 MiB | 158 ms | 55 | 44 | ~30 | 1,026 / 67 |
| 1 x 5 MiB | 234 ms | 79 | 61 | ~38 | 1,282 / 83 |
| 1 x 16 MiB | 1,836 ms | 234 | 197 | ~127 | 4,098 / 260 |
| 20,000 x 200 B | 705 ms | 675 | 644 | ~610-640 | 1,501 / 121 |

- Benefit starts to matter above roughly 1 MiB.
- For short lines the reader is under 10% of the cost. Decode, masking and writing are the rest. That points at #71721.
- The first wave's 16 MiB figure (1,567 ms vs 7.4 ms) isolated the reader. End to end the ratio is about 8x, not 200x.

### 3.3 The log loss (MEASURED, `lost_line_demo.py`)

One large line, then the `finished` report, through the real handlers. The main loop is held busy for 50 ms first, to imitate database work. Five runs per cell. Cells count lines that reached the trigger's own file.

| Line | Gap before `finished` | Upstream | A | B |
|---|---|---|---|---|
| 1 KiB | 0 s | 5/5 | 5/5 | 5/5 |
| 64 KiB | 0 s | **0/5** | **0/5** | **0/5** |
| 1 MiB | 0 s | 3/5 | 0/5 | 5/5 |
| 4 MiB | 0 s | **0/5** | 1/5 | 2/5 |
| any | 0.5 s | 5/5 | 5/5 | 5/5 |

- Every line that missed the file went to the triggerer's own output. None vanished.
- The zero-gap 1 MiB and 4 MiB cells are races. Do not read 3/5 against 0/5 as a difference between variants.
- The result depends on the gap. That fits "intermittent" and "when the triggerer is busy". (INFERRED)
- Whether this is what hit the reporter is a HYPOTHESIS. Their "malformed JSON" sightings are not explained by it.

### 3.4 Equivalence (MEASURED)

`equivalence_fuzz.py`: 7,500 comparisons over random data, pre-seeded bytes and read sizes, including a repeated end of file. All variants matched upstream. It does not cover a consumer that stops early.

## 4. Root cause

`task-sdk/src/airflow/sdk/execution_time/supervisor.py` at the pinned SHA:
- `:2940` `buffer_size: int = 4096`
- `:2950` `while (newline_pos := buffer.find(b"\n")) != -1:` always starts at offset 0
- `:2963` one `recv_into` per selector callback
- `:2974` appends, then calls `process` again

A line of N bytes arrives in N/4096 reads. Read k scans 4096k bytes. Total is about N^2/8192.

Used by the task supervisor's stdout, stderr and logs (`:1101`, `:1143`), re-opened log sockets (`:2571`), the triggerer (`airflow-core/src/airflow/jobs/triggerer_job_runner.py:1963`) and the language-SDK Dag processor (`lang_sdk_processor.py:413`).

**Confidence: high** for the CPU cost. It would be falsified if scanned bytes grew linearly on `main`. They do not.

**Log loss:** `_handle_request` calls `finalize_trigger_log(id)` for each finished id. That removes the entry from `logger_cache` at once. Unread bytes on the separate log socket then resolve to `fallback_log` in `_process_log_messages_from_subprocess`. High confidence in the mechanism.

## 5. Design options

| | Change | Benefit | Risk |
|---|---|---|---|
| **A minimal** | Remember where the last search ended | Linear scan; 5 MiB line 234 to 79 ms | Cursor must reset when the buffer is cut or cleared |
| **B broader** | A, plus offset walking and 64 KiB reads | Also 15-16x fewer loop passes | Each callback runs longer, so requests and heartbeats wait longer. `run_once` is written around 4 KiB per read |
| **C architectural** | Length-prefixed frames on the log channel | No scanning | Wire change; affects language SDKs. PreethamSanji suggested it as a separate proposal |

**Recommend A alone**, about 5 lines plus tests. Leave out the end-of-file change from #71669. Offer B only if a reviewer asks, with latency numbers.

Workloads that could regress: none found for A. For B, chatty triggers sharing a loop with requests.

## 6. Benchmark strategy

- Airflow has no benchmark for this path. `dev/airflow_perf` covers scheduler timing. `airflow-core/tests/integration/performance` holds a scheduler load harness.
- #74562 (draft, dabla) proposes CodSpeed micro-benchmarks for supervisor comms. It is not merged, so do not depend on it.
- For the PR: a table of bytes scanned by line size, CPU for 1/4/16 MiB, and 200-byte lines unchanged.
- No timing assertions in tests. `AGENTS.md` bans tests that race the code.

## 7. Correctness

Must hold:
1. Each record is delivered once, in order, including its newline.
2. An unterminated tail is delivered once at end of file, even if end of file is seen twice (added by #76423).
3. Pre-seeded `data=` is scanned before the first read.
4. A consumer that stops ends the callback with `False`.
5. Records stay independent of the buffer. Do not pass a memoryview.
6. `BlockingIOError` from a stale non-blocking read must not corrupt state. `_send_frame` and `cleanup_sockets_after_kill` both rely on this.

Existing tests: `TestMakeBufferedSocketReader` in `task-sdk/tests/task_sdk/execution_time/test_supervisor.py`, 8 tests, including the double end of file. Upstream's draining tests in `test_triggerer_job.py` also use the function.

Needed: a large record over many small reads; a newline landing exactly on a read boundary; several records then a partial one; a deterministic check that bytes are not searched twice.

## 8. People and process

**Code owners** (VERIFIED, `.github/CODEOWNERS`): `/task-sdk/` ashb, amoghrajesh. Triggerer: dstandish, hussein-awala. `/shared/` ashb, amoghrajesh, potiuk. Recently active in this area without being owners: seanghaeli, jason810496, dabla (merged #76423).

**Sample, 6 PRs by non-owners in or near this area. Not a statistic.**

| PR | Opened | First human review | Outcome |
|---|---|---|---|
| #76423 triggerer stall | Nov 4 | 1 day | Merged Dec 10 (36 days) |
| #76555 supervisor decode error | Nov 5 | 4 days | Merged Nov 13 (8 days) |
| #70290 supervisor log message | Jul 23 | 69 days | Merged Oct 12 (81 days) |
| #66633 log processors (korex-f) | May 9 | 3 days | Merged Oct 8 (152 days) |
| #71669 this fix | Aug 16 | contributor only | Stale-closed (52 days) |
| #75232 masking | Oct 20 | none | Stale-closed (51 days) |

Bug fixes with an endorsed failure got through. The two pure performance PRs in this sample got no owner review. Real updates before day 45 matter. #76423 was merged although it disclosed Claude Code and Codex, so disclosure alone did not block it.

**CLA/DCO:** I found no gate for ordinary contributors in the files I read. UNVERIFIED beyond that.

**PR template:** description, tests, issue reference, AI checkbox with `Generated-by:`. It says to ping if there is no reaction after 72 hours. No newsfragment for an ordinary fix. Task SDK changes usually wait for a maintainer to approve CI, because they run all provider tests.

## 9. Effort, hardware, GSoC

- Option A: 1-2 days, including Breeze setup and understanding the select loop. Hardware: this machine is enough.
- GSoC (VERIFIED in ASF Jira): Airflow had GSOC-329 in 2026 ("Contribution & Verification Agent Skills", mentor label) and GSOC-242 in 2023. The first wave found no Airflow project in 2024 or 2025. None is about performance. I found no 2027 Airflow idea.

## 10. Reasons it might be rejected

- "Who logs 4 MB in one line?" It saves about 0.15 s of CPU per such line.
- It does not fix the issue it references. Claiming so would cost credibility.
- No maintainer has asked for it. An identical fix already got silence.
- The original author may resubmit.
- A reviewer may prefer Option C, or want the reader rewritten.
- Performance-only work is easy to ignore in a queue of over 1,000 open PRs.

## 11. Sibling: #71721, secret-masking cost per log line

**Status (VERIFIED):** open, no assignee. Labels include `area:performance`. Reporter giri-builds ticked willing to submit a PR (Aug 17). bhasker87 offered to investigate on Sep 8. No PR from either was found.

**Prior PR #75232** by olmaks: opened Oct 20, stale-closed Dec 10. ashb, amoghrajesh and potiuk were requested; **no human reviewed it**. olmaks has no open PRs. They report a 100k-line BashOperator task going from 12.5 s to 6.7 s (UNVERIFIED).

**Still on `main` (VERIFIED):** `SecretsMasker.should_hide_value_for_key` at `shared/secrets_masker/src/airflow_shared/secrets_masker/secrets_masker.py:614`. Four regex substitutions per key, no cache. #74840 (potiuk, merged Oct 16) made it heavier by adding camelCase matching. That change was a correctness fix.

**MEASURED** (`sibling_71721_masking.py`, real supervisor log path, 20,000 lines, best of 5, indicative). Six key checks per line, so 24 regex substitutions per line:

| Variant | us per line |
|---|---:|
| Upstream | 36.2 |
| Cached, key includes a rebuilt frozenset | 20.9 |
| Cached, cheap key (upper bound, not safe as is) | 16.5 |
| Key check removed (floor) | 15.3 |

Output bytes were identical in all four. This covers the supervisor half only, not a full task run.

**Overlap:** the masker is busy. #77232 (more patterns), #78567 (more loggers masked) and #79694 (potiuk, opened yesterday, masks trigger logs) are open. None was seen to change this function, though I did not read their diffs. More masking makes this hot path matter more.

**Risks:** security-sensitive. The cache key must include the sensitive-field configuration, stay bounded, and fail closed for unhashable keys.

**Demand:** no maintainer has spoken on the fix. dabla cited the 2.64x regression from #71721 as motivation in #74562.

**First step:** ask olmaks on #75232 whether they plan to reopen. If not, submit only the key cache, with credit. Leave the JWT shortcut and the compact log format out. potiuk is the natural reviewer because he wrote #74840 and owns `/shared/`.

## 12. Sibling: #69814, reuse the cached Dag when the version is unchanged

**Status (VERIFIED):** open, no assignee, no comments visible. Reporter and PR author viiccwen.

**Prior PR #69815:** closed by the stale bot **today**, Dec 24. ephraimbuddy said on Oct 28 that comparing hashes is "a sound way to skip deserialization" and "Looks sound". On Nov 3 he left three comments: two documentation wordings, and one marked non-blocking. No reply is shown after that. The code was one small round from approval.

**Still on `main` (VERIFIED):** `DBDagBag.get_latest_version_of_dag`, `airflow-core/src/airflow/models/dagbag.py`, always loads the row and calls `_read_dag`.

**Benefit (UNVERIFIED, author's table):** PostgreSQL 14, 305 KB payload, 30.4 to 3.9 ms. I did not reproduce it.

**Availability: ask first, with real patience.** The closure is hours old and falls on a holiday. viiccwen has no open PRs but had one merged on Nov 27. Ask on #69815 and wait at least two weeks.

**Agreed follow-up either way:** ephraimbuddy suggested selecting only the version id and hash first, since a hit still parses the whole JSON column. This depends on #69815 landing.

**Risk:** callers that get a fresh Dag today would share a cached one. Check for mutation, for example `load_op_links`.

## 13. Which one first

**#71721 masking.** It has the widest effect of the three, needs no database, has a reproducible result, and is a small diff. The weak points are no maintainer voice and security-sensitive code.

**#69814 has the best chance of merging**, because a maintainer already agreed with the design. It is second only because its author may still finish it. If they hand it over, do it first.

**#66158** is worth doing later as a small follow-up, once the engineer is known in `supervisor.py`.

**Useful now without claiming anything:** test #79253 with a 1-4 MiB last line and report the result. It is the PR that addresses what #66158 reports, and `lost_line_demo.py` is close to a test case. The human should check first that its byte budget covers a large final line; I did not run that PR.

## 14. Proposed scores

| Criterion (max) | #66158 | #71721 | #69814 |
|---|---:|---:|---:|
| Production impact (18) | 5 | 13 | 10 |
| Measured benefit (15) | 7 | 11 | 10 |
| Technical depth (12) | 4 | 5 | 6 |
| Maintainer demand (12) | 2 | 4 | 9 |
| Reproducibility (10) | 10 | 9 | 7 |
| Feasibility (10) | 9 | 9 | 7 |
| Ownership potential (8) | 4 | 5 | 5 |
| GSoC (7) | 2 | 2 | 2 |
| Portfolio (5) | 2 | 4 | 4 |
| Reviewability (3) | 3 | 3 | 3 |
| **Subtotal** | **48** | **65** | **63** |
| Penalties | -7 | -5 | -7 |
| **Net** | **41** | **60** | **56** |

- #66158: -4 because the reported symptom is owned by #79253 and the earlier author is active; -3 for no maintainer interest.
- #71721: -3 security correctness; -2 no maintainer voice.
- #69814: -5 author may resume; -2 shared mutable Dag objects.

No contribution-policy conflict was found for any of the three.

## 15. Field-by-field

| Field | Value |
|---|---|
| Repository | apache/airflow |
| Issue URL | https://github.com/apache/airflow/issues/66158 |
| Current status | Open, unassigned, needs-triage; last comment Jul 28 (VERIFIED) |
| Last checked | 2026-12-24 22:59 UTC |
| Problem | Reader rescans the whole buffer after every 4 KiB read (VERIFIED) |
| User impact | CPU and delayed socket reads for lines over ~1 MiB (MEASURED); not the cause of the log loss I reproduced (MEASURED) |
| Source files | `task-sdk/src/airflow/sdk/execution_time/supervisor.py:2935`; `airflow-core/src/airflow/jobs/triggerer_job_runner.py:1963` |
| Existing implementation | `bytearray.find` from offset 0, 4 KiB per callback (VERIFIED) |
| Root cause | No search position kept between reads (VERIFIED, high confidence) |
| Evidence | Section 3 |
| Proposed investigation | Test #79253 with large last lines |
| Possible implementation | Option A |
| Benchmark strategy | Section 6 |
| Correctness risks | Section 7 |
| Effort | 1-2 human days |
| Hardware | Ordinary Linux machine; Docker for Breeze |
| Maintainer activity | Owners ashb, amoghrajesh; sample in section 8 |
| Related PRs | #71669, #76423, #79253, #78403, #78617, #79420 |
| Competing work | None open on the scan; log loss owned by #79253 |
| Contribution instructions | Section 2 |
| AI policy | Disclosure required; no agent co-author (VERIFIED) |
| GSoC relevance | Low. One 2026 Airflow project, unrelated (VERIFIED) |
| Proposed score | 48 - 7 = 41 |
| Confidence | High on code, counts and status; medium on reviewer interest |
| Rejection reasons | Section 10 |

## 16. Not verified

- No Breeze, no upstream test suite, no real triggerer with a database.
- The full diffs of #79253, #79420, #77232, #78567 and #79694 were not read.
- The reporter's environment. My loss reproduction matches the symptom, not their logs.
- The second report in the issue (GCS, always empty) was not investigated.
- Whether korex-f, olmaks or viiccwen intend to return.
