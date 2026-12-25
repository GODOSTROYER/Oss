# Dossier: arrow-rs-base64 (apache/arrow-rs #11082)

Checked 2026-12-24 22:47-23:02 UTC. Labels: VERIFIED (fetched this session), MEASURED (run this session), INFERRED, HYPOTHESIS, UNVERIFIED.

## Verdict

Real, easy to reproduce and easy to fix, but **low value as a flagship**: almost nobody calls these kernels.
- A census of all 140 crates on crates.io that depend directly on `arrow-cast` found **one** real caller of `b64_encode` (parquet2json, 35 stars) and **zero** callers of `b64_decode`. DataFusion has its own implementation.
- The reporter offered to write the PR and has not withdrawn. The human must ask first.
- The first-wave slicing hypothesis is confirmed: decode cost per slice is proportional to the parent, so bytes requested grow quadratically. Wall time follows only with some allocators and sizes. This is not mentioned in the issue.

Use it as an optional one-to-three-day warm-up contribution if the reporter hands it over, not as the main project.

## 1. Status today

- VERIFIED: https://github.com/apache/arrow-rs/issues/11082, "Avoid processing retained payloads of null values in Base64 kernels", opened 2026-09-14 by yongster. Open, no assignee, no labels shown, no comments, Development section "No branches or pull requests".
- VERIFIED, the offer (under "Describe the solution"): "I can open a PR covering encode and decode together: same file, same retained-payload semantics, shared tests."
- VERIFIED, **Willingness to contribute: no answer exists.** The issue has no such field. The dropdown was added to the form on 2026-11-12 by #12175 (https://github.com/apache/arrow-rs/commits/main/.github/ISSUE_TEMPLATE/feature_request.yml), two months after the issue was filed.
- PR searches (VERIFIED):
  - `is:pr 11082`: 0 results.
  - `is:pr base64`: 29 results, 0 open. First 25 read; none implements this.
  - `"hidden under nulls" OR "null rows" OR "payload" created:>2026-08-01`: 89 results, first 25 read, none on base64.
  - `null payload OR "retained" arrow-cast created:>2026-09-14`: 51 results, first 25 read, none on base64.
  - `is:pr author:yongster`: 13 PRs, all closed (10 merged, 3 closed unmerged), none on base64.
  - Unread pages of the two keyword searches are a residual gap. The base64 search showing 0 open PRs makes a hidden competitor unlikely.
- VERIFIED: 19 commits on `arrow-cast/src/base64.rs` (https://github.com/apache/arrow-rs/commits/main/arrow-cast/src/base64.rs). None fixes this. The newest is the SPDX header change of 2026-11-05 (#12082).
- Reporter activity (VERIFIED): `involves:yongster updated:>2026-10-25` returns 3 items; the last own work is #10991, merged 2026-10-27. The reporter commented `take` on sibling #11084 but never on #11082. INFERRED: probably dormant here, but that is not a release of the work. AGENTS.md says not to assume so.
- Precedent (VERIFIED): sibling issue #11083 by the same reporter was resolved through someone else's PR, #12529. Its body contained no PR offer, so it is not equivalent.

**Availability: ask first.**

## 2. Policy

AGENTS.md (https://github.com/apache/arrow-rs/blob/main/AGENTS.md, read at the pinned SHA, VERIFIED):
- "If the issue's "Willingness to contribute" answer is "I plan to contribute ... independently", treat the reporter as assigned, even when the issue has no assignees." Not triggered: there is no answer.
- "Also check recent comments and linked pull requests for work already in progress. If another contributor is working on an unassigned issue, ask the user to coordinate with them before proceeding."
- "Do not assume an old assignment or lack of recent activity permits taking over an issue."
- "If ownership cannot be verified, stop before starting work, not just before submitting a PR."
- "If new benchmarks are needed, add them as the first commit of the PR and pass that commit's SHA as `baseline.ref`".

CONTRIBUTING.md (https://github.com/apache/arrow-rs/blob/main/CONTRIBUTING.md, VERIFIED):
- Claim an unclaimed issue by commenting the single word `take`.
- "users without write access are limited to **3 open, non-draft PRs** at a time."
- "Only submit a PR if you are able to debug and own the changes yourself"; "Be upfront about AI usage and summarise what was AI-generated".
- Performance PRs must name the targeted benchmarks, say which part produces the gain, cover predictable and random input, and name inputs that get slower.

Arrow project page (https://arrow.apache.org/docs/dev/developers/overview.html, VERIFIED through the page summarizer): fully AI-generated PRs with little author engagement "may be closed without further review"; "AI agents should never tag or ping maintainers".

Class: **disclosure required**. No exclusion.

**First public step, by the human personally:** comment on #11082, in their own words, addressed to yongster: ask whether they still intend to open the PR, and offer the sliced-decode and offset-overflow findings below. Only after a hand-over (or a maintainer saying go ahead) comment `take`, then recheck assignees just before opening the PR.
- An assistant may investigate, explain, review and help draft code the human then fully understands. The PR template has an "AI usage disclosure" section to fill in.
- An assistant may not comment, tag anyone, claim the issue or submit.
- The code here is a private research prototype for measurement. Under AGENTS.md, implementation work for submission waits for the ownership answer.

## 3. Reproduction

Pin: `7b381758240021becd5c37aa543eca807419b77a` (2026-12-24, version 60.3.0; still main's head at 23:02 UTC). base64 0.23.1, rustc 1.100.1, x86_64. Scripts, README and raw output: /home/user/Oss/oss-engineering/investigations/arrow-rs-base64/. Release build with a counting global allocator.

**Noise:** load average was about 15 on 4 vCPUs. Times are indicative; differences under about 1.5x mean nothing here. Byte counts are deterministic.

### 3a. Payloads hidden under nulls (MEASURED)
16,384 rows x 1,024 bytes, nulls introduced with the real `nullif` kernel, glibc malloc, median of 31.

| Case | current | prototype | bytes allocated, current -> prototype |
|---|---|---|---|
| encode, 99% hidden | 15,950 us | 97 us | 22,478,964 -> 269,484 |
| encode, 90% hidden | 16,815 us | 914 us | 22,478,964 -> 2,244,876 |
| encode, 50% hidden | 18,242 us | 10,094 us | 22,478,964 -> 11,257,260 |
| encode, no nulls | 15,330 us | 14,539 us | same |
| decode, 99% hidden | 1,063 us | 105 us | 22,478,964 -> 269,484 |
| decode, no nulls | 15,153 us | 15,532 us | same |

The reporter's figures (arm64 macOS) were 3.888 ms -> 76 us encode and 188 -> 82 us decode at 99%. Same direction and size of effect; the absolute times are not comparable.

**The common shape gains much less.** When null rows already have empty payloads, which is what arrow builders produce, allocation is identical before and after. Skipping the empty calls still helps short values slightly: encode at 24 bytes and 99% null went 116 -> 39 us, at 90% null 153 -> 95 us. Decode was unchanged or slightly slower (26 -> 31 us at 99%, 309 -> 339 us at 50%); at this noise level that is a thing to check, not a finding.

### 3b. Slice-by-slice decode (MEASURED; first-wave hypothesis confirmed, with a limit)
Decode one array of 32-byte values (44 encoded) in slices of 8,192 rows. No nulls involved.

| Rows | Parent | Slices | Bytes requested, current | Bytes requested, sized to slice |
|---|---|---|---|---|
| 131,072 | 5.5 MiB | 16 | 92,801,824 | 6,294,304 |
| 524,288 | 22 MiB | 64 | 1,478,500,576 | 25,174,240 |
| 2,097,152 | 88 MiB | 256 | 23,630,739,424 | 100,693,984 |

Each 4x in rows gives 16x in bytes: exponent 2.0 for current, 1.0 for the prototype.

Wall time for the whole array in 256 slices, median of 5:

| Allocator | Parent | current | prototype |
|---|---|---|---|
| glibc | 2.8 MiB | 48.7 ms | 2.1 ms |
| glibc | 22 MiB | 563 ms | 31 ms |
| glibc | 44 MiB | 73 ms | 65 ms |
| glibc | 88 MiB | 80 ms | 84 ms |
| mimalloc | 22 MiB | 519 ms | 29 ms |
| jemalloc | 2.8 MiB | 8.0 ms | 2.0 ms |
| jemalloc | 22 MiB | 38 ms | 30 ms |

- `perf` on the glibc 22 MiB case: **90.5% of samples in memset**, 4.3% in the actual base64 decode.
- The time penalty disappears on glibc at 44 MiB and above. INFERRED: glibc's dynamic mmap threshold is capped at 32 MiB, so larger zeroed requests come from fresh mmap pages that are zeroed lazily; smaller ones reuse heap memory that must be cleared. The minor-fault counts agree (0 below, thousands above).
- So "decoding slices is quadratic" is always true for bytes requested, and true for time only below that size on glibc, on mimalloc in the sizes run (up to 44 MiB, 16 slices: 235 vs 85 ms), and weakly on jemalloc. Do not claim more.

### 3c. Memory kept by the outputs (MEASURED)
11 MiB parent, 256 slices, all outputs kept alive. Logical output is 8 MiB.

| Allocator | Kernel | Live bytes / `get_array_memory_size` | RSS growth |
|---|---|---|---|
| glibc | current | 2,817 MiB | 12 MiB |
| glibc | prototype | 12 MiB | 12 MiB |
| jemalloc | current | 2,817 MiB | 12 MiB |
| mimalloc | current | 2,817 MiB | **523 MiB** |
| mimalloc | prototype | 12 MiB | 4 MiB |

Any memory accounting based on `get_array_memory_size` would over-report about 350x against logical size. No current caller of this function is known to do that.

### 3d. Spurious panic (MEASURED; not in the issue)
`b64_encode` on a one-row, all-null `i32` array hiding 1.65e9 bytes panics: "offset overflow: 2200000000 does not fit in i32". The prototype returns one null with 0 bytes. This is a correctness argument for the encode change, although such an array is very unusual.

### 3e. Who uses it (VERIFIED for crates.io, UNVERIFIED beyond)
`census.py` downloaded the latest version of all 140 crates with a direct dependency on `arrow-cast` (0 failures) and searched for the module path and function names.
- parquet2json 4.4.0 (27,611 downloads) calls `b64_encode` in `src/cast.rs`. It feeds arrays read from Parquet. INFERRED: the reader writes empty payloads for nulls, so even this caller would not see the headline gain.
- arrow-json contains it only in a doc example; its own binary encoding is hex.
- vgi and bigtext define unrelated functions with the same names.
- The `arrow` umbrella crate re-exports `cast`, `parse`, `display` and `pretty` from arrow-cast, not `base64` (read in `arrow/src`), so indirect use needs a direct dependency.
- DataFusion's `encode`/`decode` use the `base64` crate directly in `datafusion/functions/src/encoding/inner.rs`. Its decode already sizes the buffer to the slice's offset span (`estimate_byte_data_size`) and truncates the length afterwards. A useful precedent for the fix.
- Not covered: applications not on crates.io. GitHub code search needs a login, so it could not be run.

## 4. Root cause (at the pinned SHA)

- `arrow-cast/src/base64.rs:28-31`: `b64_encode` computes an output length for every offset pair and never consults the null buffer. Lines 37-41 encode every row, null or not.
- `arrow-cast/src/base64.rs:59-60`: `b64_decode` uses `array.values().len()`. `arrow-array/src/array/byte_array.rs:312-320` documents that `values()` "can include bytes that are not part of any value"; for a slice it is the entire parent buffer. Decode does skip null rows (line 66 onward), so only its allocation is wrong.
- Line 82 returns the oversized vector untrimmed, so the excess lives as long as the output.
- Confidence: **high**. Changing only these points removes the effect in both bytes and time. It would be falsified if a build with only the buffer size changed still requested parent-sized memory; it does not.

## 5. Design options

- **A, minimal:** size the decode buffer from `offsets.last() - offsets.first()`. Fixes slicing (3b, 3c), one line, no new branch. Leaves hidden nulls alone.
- **B, broader (recommended):** A, plus sum only valid ranges when nulls exist, plus give null rows zero length in encode and iterate valid rows only, with a separate no-null path. Matches the reporter's proposal and also fixes 3d. `OffsetBuffer::has_non_empty_nulls` could gate the slower path; `NullBuffer::valid_slices` and `valid_indices` already exist.
- **C, architectural:** compact hidden payloads in `nullif`/`filter`/`concat`, or add shared helpers for binary kernels. The reporter considered and rejected the first as "a much larger behavior change". Not justified by known usage.

Workloads that could regress under B: random null masks around 50% with very short values, where row-wise iteration adds branches. Not resolvable at this noise level; needs a quiet machine or the project's benchmark bot.

A further trim (allocate three quarters of the encoded length, or shrink afterwards) saves up to 25% but interacts with the engine's size estimate and adds a copy. Leave it out of a first PR.

## 6. Benchmark strategy

- Add `arrow-cast/benches/base64.rs` (criterion, `harness = false`, entry in `Cargo.toml`) as the **first commit**. No base64 bench exists today.
- Cases: encode and decode; 24- and 1,024-byte values, constant and random length; no nulls; random nulls with empty payloads; nulls with hidden payloads at 50% and 99%; decode of an 8,192-row slice of a large parent.
- Use `critcmp` locally, and ask for the runner with `baseline.ref` set to the bench commit's SHA.
- Report bytes allocated for the slice case, since its time depends on the allocator. Say plainly that hidden payloads are unusual.

## 7. Correctness

Invariants:
- Output length, null buffer and every valid value unchanged. Only bytes under nulls may change, which arrow equality ignores.
- Encode output still goes through `try_new` UTF-8 validation: `Engine` is a safe trait (#10284, #10324). Keep the final length assertion.
- Invalid base64 in a valid row is still an error; garbage under a null is still ignored.
- Offsets monotonic, both `i32` and `i64`, slices with non-zero first offset, empty arrays, all-null arrays.
- The decode buffer must hold each remaining row. In base64 0.23.1, `decode_slice` documents an error when output is "smaller than the estimated decoded length"; in practice the standard engines accepted exact encoded-length buffers in every case run. A custom `Engine` with a strict check could fail near the end of a tight buffer. The current code has the same exposure on an unsliced array, so B adds none there, but slices lose their accidental headroom.

MEASURED: prototypes matched current output in 840 combinations of slices, null rates, widths 0-11 and padded/unpadded engines, plus garbage under a null.

Existing tests: `test_b64` (no nulls, no slices), `test_b64_decode_invalid_input`, `test_b64_encode_rejects_invalid_utf8`. Needed: nulls with hidden payloads, slices, unpadded short values at the end of a tight buffer, `i64` offsets, a check that output buffer size does not depend on the parent. The upstream test suite was not run against a patch, because no upstream patch was made.

## 8. People and process

- No CODEOWNERS file at the root or in `.github` (VERIFIED). Jefffrey reviewed and merged the last functional change to this file (#10324). Also active on arrow-cast performance: mbutrovich, Rich-T-kid, alamb.
- Sample of 6 recent arrow PRs (VERIFIED, dates only, contributor status not checked beyond the listing):

| PR | Opened | First human review | Outcome |
|---|---|---|---|
| #10324 (this file) | Jul 11 | Jul 12 | merged Jul 19 |
| #11137 (yongster) | Sep 19 | Sep 24, after a ping | closed by author Sep 25 |
| #12057 | Nov 3 | Nov 3 | merged Nov 4 |
| #12462 | Nov 25 | Nov 25 | open, changes requested |
| #12533 | Dec 2 | Dec 3 | merged Dec 20, AI use disclosed |
| #12551 | Dec 4 | Dec 7 | open |

  Time to first review: median 1 day, range 0-5, n=6. Hand-picked, so not representative.
- On #12462 Jefffrey asked for benchmark numbers the same day and later called the gains "smaller than expected". Expect that standard.
- No CLA or DCO requirement is mentioned in the CONTRIBUTING.md sections read. PR template: linked issue, rationale, changes, tests, user-facing changes, AI usage disclosure. Fork CI must be enabled first. PR title becomes the squash commit.

## 9. Effort, hardware, GSoC

- 1-3 human days: half a day to understand, half for the bench, one for code and tests, the rest review. No special hardware; aarch64 numbers can come from the benchmark bot.
- GSoC: VERIFIED that a search of arrow-rs issues for GSoC terms returns 0 results. The first-wave history file lists no Arrow ASF project. No route for this project is evident; do not claim one.

## 10. Why it might be rejected

1. The reporter comes back with their own PR.
2. "Who hits this?" There is no good answer: no known decode caller, and one encode caller that probably never has hidden payloads.
3. No maintainer has commented in over three months. With about 240 open PRs and a stated review shortage, it can sit unreviewed.
4. The large ratios come from an artificial input. A reviewer may see the PR as benchmark-driven.
5. The slice-time result depends on allocator and size; overstating it would cost credibility.
6. Extra branches for a rare case could slow the ordinary one.

## 11. Field summary

| Field | Value |
|---|---|
| Repository | apache/arrow-rs, crate arrow-cast (VERIFIED) |
| Issue | https://github.com/apache/arrow-rs/issues/11082 (VERIFIED) |
| Current status | open, unassigned, no comments, no PR, live reporter offer (VERIFIED) |
| Last checked | 2026-12-24 23:02 UTC |
| Problem | encode processes bytes under nulls; decode allocates for the whole parent buffer (MEASURED) |
| User impact | very small: 1 published encode caller, 0 decode callers (VERIFIED on crates.io) |
| Source files | `arrow-cast/src/base64.rs`, `arrow-cast/Cargo.toml`, new `arrow-cast/benches/base64.rs` |
| Existing implementation | section 4 (VERIFIED) |
| Suspected root cause | confirmed, high confidence (MEASURED) |
| Evidence | section 3 (MEASURED) |
| Proposed investigation | complete, except a quiet-machine or bot run for short random-null input |
| Possible implementation | option B |
| Benchmark strategy | section 6 |
| Correctness risks | low; section 7 |
| Effort | 1-3 days (INFERRED) |
| Hardware | ordinary x86_64 machine |
| Maintainer activity | none on the issue; Jefffrey most likely reviewer (INFERRED) |
| Related PRs | #10324, #4975, DataFusion #25481 and #12675 |
| Competing work | no PR; reporter's offer |
| Contribution instructions | ask, then `take`, then bench-first PR |
| AI policy | disclosure required, human must own the change (VERIFIED) |
| GSoC relevance | none found |
| Confidence | high on the technical facts, medium on impact outside crates.io |

## 12. Proposed score

| Criterion | Score | Reason |
|---|---|---|
| Production impact | 2/18 | opt-in API with almost no callers |
| Measured benefit | 9/15 | large and deterministic, but on unusual inputs |
| Technical depth | 4/12 | sizing plus null handling; the allocator analysis is the interesting part |
| Demand and alignment | 2/12 | no maintainer has spoken |
| Reproducibility | 10/10 | deterministic |
| Feasibility | 9/10 | small, no special hardware |
| Ownership potential | 2/8 | one 85-line module |
| GSoC | 0/7 | no route found |
| Portfolio | 2/5 | tidy, modest |
| Reviewability | 3/3 | about 30 lines plus tests |
| **Subtotal** | **43** | |
| Penalty: unclear maintainer interest | -4 | silence for three months |
| Penalty: competing claim | -4 | outstanding offer from the reporter; no implementation seen |
| **Total** | **35** | |

Policy exclusion: none, provided the ask-first step is respected.
