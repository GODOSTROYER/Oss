# polars-25707: LazyFrame pickling writes every data byte as a msgpack integer

Checked 2026-12-24 23:01-23:13 UTC. Labels: VERIFIED (fetched or read this session), MEASURED (run here), INFERRED, HYPOTHESIS, UNVERIFIED.
GitHub pages were read through a summarising fetcher, so issue/PR text is a paraphrase unless quoted. Repository files were read raw at `09801af683a14848180c37bd8a3166f6703ba6e5` (main, 2026-12-24).

## Bottom line
- **Root cause confirmed.** `DataFrameSerdeWrap` hands serde `&[u8]` chunks, which serde writes as sequences of integers. Bytes >= 128 cost two bytes each.
- **It is a regression, and nobody has said so on the issue.** 1.35.2 wrote a byte string; PR #25190 (the fix for #25040) changed that, first seen here in 1.36.1. LazyFrame size went from 1.00x to 1.50x of the DataFrame, and CPU at 160 MB rose about 7x to serialize and 14x to deserialize.
- **The compatibility worry is mostly gone.** The unmodified 1.36.1 and 2.2.0 wheels read the proposed format correctly. This corrects the first wave, which said new-to-old would break.
- **The fix is small** (about 30-60 lines with tests). The real design question is peak memory, not format.
- **Limits:** P-low, a one-off, thin GSoC value. LoicEm offered to work on it on 2 Jun 2026 and got no answer, so ask before starting.
- **Not done:** no patched Polars was built. The gain is supported by the old release and by an isolated model, not by a patched wheel.

## 1. Status today
| Field | Value | Label |
|---|---|---|
| Repository | pola-rs/polars, branch `main` | VERIFIED |
| Issue | https://github.com/pola-rs/polars/issues/25707, "Pickling for large `LazyFrame`s way slower than for `DataFrame`s" | VERIFIED |
| State | Open. Labels accepted, P-low, performance, A-serde. No assignee, project, or linked PR | VERIFIED |
| Opened | 9 Dec 2025 by hallmeier: about 60 s vs 4 s | VERIFIED |

Comments (all of them, VERIFIED):
1. ritchie46 (Member), 10 Dec 2025: a LazyFrame "is a DAG, so it has a more generic serialization protocol".
2. nameexhaustion (Collaborator), 10 Dec 2025: "optimization opportunity here (e.g. chunking the dataframe before serialization)", but "very low priority".
3. LoicEm, 2 Jun 2026: benchmark on 100k x 600, blames buffering into one vector. "If anyone is able to give me pointers on how to change that, I would be happy to give it a try !" No reply or reaction.

No comment names the integer encoding or #25190.

PR searches (github.com/pola-rs/polars/pulls, VERIFIED):
- `25707`: 0 results. `pickle LazyFrame`: 15, none about speed or size. `serialize DSL`: 46, first 25 read, none relevant.
- Open PRs matching `DataFrameSerdeWrap OR msgpack OR rmp OR serde`: 5, none relevant.
- `performance serialization LazyFrame bytes` since June: 1, unrelated (#29019).
- By person: LoicEm 0 PRs, hallmeier 0 PRs. ritchie46's 17 open: none. nameexhaustion's 58 open: first 25 read, none.
- Closest open PR: #31740 (dancsi, 21 Dec) serializes Arrow union types; its description does not touch this encoding.
- Limits: GitHub searches titles, bodies and comments, not diffs. Unpushed work is invisible.

Commit history of `crates/polars-plan/src/dsl/serializable_plan.rs` (26 commits listed, VERIFIED): no fix since #25190. The `_serde_impl` block is unchanged between py-2.2.0 and main.

**Availability: ask_first.**

## 2. Policy
`AI_POLICY.md` (https://github.com/pola-rs/polars/blob/main/AI_POLICY.md), verbatim, VERIFIED:
> **Agents are strictly forbidden from interacting with our repository.** This includes but is not limited to posting issues, making pull requests, posting comments, posting code reviews, adding reactions, etc. Any interaction on our repository must be done by a human.

> **All AI usage in any form must be disclosed.** You must state the tool(s) you used (e.g. Claude Code, Cursor, Amp) along with the extent that the work was AI-assisted.

> **Pull requests with AI-generated code can only be for accepted issues.** [...] If AI isn't disclosed but a maintainer suspects its use, the PR will be closed.

> **AI-generated code must have been fully verified with human use.**

> **Issues and discussions can use AI assistance but must have a full human-in-the-loop.** This means that any content generated with AI must have been reviewed _and edited_ by a human before submission.

> **No AI-generated media or text (other than code) is allowed (art, images, videos, audio, etc.).** Code (docstrings included) is the only acceptable AI-generated content

It also bars AI on "good first issue" (this issue does not have that label) and asks for concise, relevant code comments.

`docs/source/development/contributing/index.md`, verbatim, VERIFIED:
> Feel free to pick any issue with an [accepted] label that is not already assigned.

> If you would like to take on an issue, please comment on the issue to let others know. You may use the issue to discuss possible solutions.

First-time contributors:
> You must post a screenshot of **you** (not your AI) successfully running the test suite (`make test`), locally on your machine (not the CI). The screenshot must show your terminal window borders clearly, it must not be cropped to only show text.

They may also have only one open PR at a time, and the change may not be trivial.

**First public step (human only):** comment on #25707, in their own words. Acknowledge LoicEm's offer and ask whether they are working on it; state the cause (#25190 changed bytes to integer sequences); ask maintainers about chunk size and whether they want `DSL_VERSION` bumped. Leave reasonable time for an answer.

**AI may:** read code, draft code and tests, run local benchmarks, all disclosed.
**AI may not:** post, comment, react, review, or open the PR. The PR description should be written by the human, since only code is accepted as AI-generated content.

The policy does not exclude this item: the issue is accepted. It does exclude any agent-driven submission.

## 3. Reproduction
Scripts and commands: `/home/user/Oss/oss-engineering/investigations/polars-25707/`. PyPI wheels, Python 3.13, `POLARS_MAX_THREADS=2`.
**Noise:** load average was 13-17 on 4 vCPU. Times are indicative; sizes and peak-heap figures are deterministic or close to it.

### Size and time (MEASURED: 100k rows x 100 random f64, 80 MB, median of 5)
| Polars | Pickled LazyFrame / DataFrame size | dumps ratio | loads ratio |
|---|---|---|---|
| 1.35.1 | 1.000 | 1.1x | 1.6x |
| 1.35.2 | 1.000 | 1.7x | 2.2x |
| 1.36.1 | 1.499 | 6.7x | 18.5x |
| 2.2.0 | 1.499 | 11.0x | 21.8x |

2.2.0 absolute: LazyFrame 2.06 s / 2.03 s, DataFrame 0.19 s / 0.09 s. Small i64 values keep the size ratio at 1.000 but are still 8.5x / 10.9x slower.

### CPU time by payload (MEASURED, one run each, fresh process)
| Raw MB | 1.35.2 Lazy ser / de | 2.2.0 Lazy ser / de | 2.2.0 DataFrame ser / de |
|---|---|---|---|
| 9.6 | 0.028 / 0.013 s | 0.192 / 0.161 s | 0.015 / 0.004 s |
| 40 | 0.091 / 0.048 s | 0.749 / 0.728 s | 0.075 / 0.017 s |
| 160 | 0.444 / 0.203 s | 3.069 / 2.918 s | 0.359 / 0.090 s |

Cost is linear in bytes. Against 1.35.2 at 160 MB, 2.2.0 uses 6.9x the CPU to serialize and 14x to deserialize.

### Proof from the bytes (MEASURED, deterministic, 2.2.0)
100k UInt8 rows of one value, `serialize()` length:

| Value | DataFrame | LazyFrame |
|---|---|---|
| 1, 127 | 100,360 | 100,673 |
| 128, 200, 255 | 100,360 | 200,673 |

The step at 128 is where msgpack integers go from one byte to two. The stream shows `cc ff cc ff cc ff ...` (`cc` = uint8 marker). In 1.35.2 the size is 100,612 for every value.

### Wire compatibility (MEASURED)
`02_wire_compat.py` takes a real payload, rewrites each chunk as msgpack `bin`, keeps the header, and loads it with the **unmodified** wheel. 1.36.1 and 2.2.0 both returned equal frames for all 8 cases: strings with nulls, empty, zero-column, self-join, filter/select, and 100-byte chunks.
The unmodified 2.2.0 reader also got faster on a 20 MB frame: 0.468 s to 0.063 s (DataFrame: 0.004 s).

### Isolated codec model (MEASURED, not a Polars build)
`codec_bench` uses the crates Polars pins (rmp-serde 1.3.1, serde_stacker 0.1.14) on 80 MB of real IPC bytes. Median of 5; peak heap excludes the input.

| Step | Time | Output | Peak heap |
|---|---|---|---|
| Encode, current | 1768 ms | 119.9 MB | 134 MB |
| Encode, `serialize_bytes` | 42 ms | 80.0 MB | 80 MB |
| Decode, current format and reader | 2223 ms | | 134 MB |
| Decode, bytes, one chunk | 79 ms | | **214 MB** |
| Decode, bytes, 16 MiB chunks | 69 ms | | 114 MB |
| Decode, bytes, 1 MiB chunks | 48 ms | | 82 MB |

- 180 old/new format x old/new reader round trips passed over 9 chunk sizes and 4 lengths. JSON output is byte-identical.
- **A one-line alternative does not work:** `rmp_serde::Serializer::with_bytes(BytesMode::ForceIterables)` changed nothing here. INFERRED: serde_stacker wraps each item, which hides the slice from rmp-serde.

## 4. Root cause (confidence: high)
At `09801af`, VERIFIED:
- `crates/polars-plan/src/dsl/serializable_plan.rs:804-820`: `serializer.collect_seq(bytes.chunks(max_byte_slice_len()))`. Each item is `&[u8]`, and serde serializes that as a sequence, one integer per byte.
- Same file, `:822-840`: `let bytes: Vec<Vec<u8>> = Vec::deserialize(deserializer)?` reads one element at a time.
- Same file, `:795-802`: chunk limit `u32::MAX`, with the comment "Limit for rmp_serde".
- `crates/polars-core/src/serde/df.rs:159-190`: the plain `DataFrame` impl does it right, with `serialize_bytes` and `deserialize_map_bytes`.
- `crates/polars-utils/src/pl_serialize.rs:132-139`: `serialize_dsl` is msgpack through serde_stacker.

Origin (VERIFIED): at tag py-1.35.2 the plan held `SlotMap<DataFrameKey, DataFrame>`. #25190 (nameexhaustion, 6-7 Nov 2025, approved by ritchie46) introduced the wrapper to fix #25040, where `bin` lengths overflowed `u32`. The page shows no benchmark or discussion of the encoding.

What remains after a fix: serde still needs one extra copy each way, as nameexhaustion explained in #20641. **LazyFrame will not equal DataFrame.** Expect something near 1.35.2: 1.1-1.7x dumps, 1.6-2.2x loads.

LoicEm's buffering theory is only a small part: 1.35.2 buffered too and was fast.

Would falsify this: a patched build whose serialize time stays far above 1.35.2, or a payload whose size does not step at 128.

### Same defect next door (VERIFIED / MEASURED)
`ScanSources::Buffers(Arc<[Buffer<u8>]>)` (`scan_sources.rs:55`), serializable since #28568 (Jul 2026), uses the generic `Buffer<T>` serde (`polars-buffer/src/buffer.rs:428-457`). `scan_parquet(bytes)` on an 18.8 MB file serialized to 28.0 MB (1.49x). Nobody has reported it that I found.
**Trap:** rmp writes `bin` lengths as `data.len() as u32`, so a plain `serialize_bytes` there would silently corrupt buffers over 4 GiB, repeating #25040. It needs the same chunking.

## 5. Design options
**A. Minimal.** Write each chunk with `serialize_bytes`; read through `deserialize_map_bytes(d, |b| b.into_owned())`, which accepts bytes and integer sequences.
- Gain: about 40x less encode work and 28x less decode work in the model; output 1/3 smaller for random floats.
- Risk: decode peak heap rises from 134 to 214 MB at 80 MB, because rmp-serde buffers the whole chunk and then it is copied.

**B. Minimal plus smaller chunks (recommended).** A, and lower the default chunk size from 4 GiB to about 16 MiB.
- Gain: same speed, peak heap below today's in the model. Matches nameexhaustion's "chunking" hint. Existing cursor already handles many chunks.
- Risk: more small allocations; the size needs a justification. 1.35.2 had a higher peak RSS than 2.2.0 at 160 MB (1176 vs 862 MB), so check RSS on a real build. HYPOTHESIS: large single writes through the Python file object caused that.

**C. Architectural.** Put frames outside msgpack as length-prefixed IPC sections, or use pickle protocol 5 out-of-band buffers, to reach DataFrame parity.
- Risk: new framing, a real version break, and Polars Cloud reads this format. Out of proportion for a P-low issue.

Recommend B. Mention `ScanSources::Buffers` on the issue and let maintainers decide whether it belongs in the same PR.

Could regress: tiny frames (a few bytes of overhead, not measurable) and peak memory if chunks stay at 4 GiB.

## 6. Benchmark strategy
- The repo has no serialization benchmark (VERIFIED: nothing in `py-polars/tests/benchmark` or crate `benches` mentions pickle or serialize). CI runs an external polars-benchmark suite, on PRs only when labelled.
- Follow the style of accepted PRs: a before/after table in the description, as in #20641, #28724 and #30575.
- Show release builds of main and the branch, plus 1.35.2 as a reference and DataFrame as the floor.
- Cases: random f64 (worst size), small ints, strings with nulls, a self-join (deduplicated frame), 10 MB to 2 GB.
- Report serialized bytes, dumps, loads and peak RSS. Sizes are the strongest evidence, since they do not depend on the machine.

## 7. Correctness
Invariants:
- Round trip preserves values, dtypes, nulls, sortedness flags and zero-width/zero-row frames.
- No single `bin` over `u32::MAX` bytes.
- All chunks but the last have equal length (`FixedSizeChunkedBytesCursor` requires it) and there is at least one chunk.
- Shared frames stay stored once.
- JSON output is unchanged and still readable.
- `serialize()` stays deterministic (tested by `..._25719`).

Versioning (VERIFIED in `plan.rs:20-26, 362-430`):
- Reading requires equal major `DSL_VERSION` and, unless `POLARS_SKIP_DSL_HASH_VERIFICATION=1` is set, an equal schema hash. The hash file differs between 1.35.2, 1.36.1, 2.2.0 and main, so cross-release pickles already fail.
- This change should not alter the hash: the schema is generated from `DslPlan`, where a DataFrame is `Vec<u8>`, not from `SerializableDslPlan`. INFERRED from code; `check-dsl-schema` in CI will confirm.
- The comment says to bump the version "if you need to make a breaking change that doesn't change the schema hashes". Since old readers accept the new format (rmp-serde 1.2.0, 1.3.0 and 1.3.1 replay `bin` as a sequence; the 1.1.2 source lacks that), a bump looks unnecessary. Ask.
- ritchie46 said in #20641 that Polars pickles are not stable across versions.
- UNVERIFIED: whether Polars Cloud or any non-Rust consumer parses this payload with another decoder.

Existing tests: `py-polars/tests/unit/lazyframe/test_serde.py` (`test_lf_serde_chunked_bytes` with chunk sizes 1, 2, 3, 100, 4294967295; pickle; JSON; determinism) and `test_dsl_plan_serialization` in `serializable_plan.rs`.

Tests to add:
- Size guard: a UInt8 frame of 255s serializes to about the DataFrame size. This pins the bug without timing.
- Legacy payload (integer arrays) still loads.
- Zero-column and zero-row frames, self-join, sortedness flags across chunks.
- Manual run over 4 GiB (the #25040 case). This needs more RAM than the shared machine allowed here.

## 8. People and process
- CODEOWNERS: `/crates/` ritchie46, orlp, c-peters; `/py-polars/` ritchie46, c-peters, alexander-beedie, MarcoGorelli, reswqa. Closest expert: nameexhaustion (wrote #25190 and #20641). VERIFIED.
- Outside first-contribution PRs (hand-picked from search results, so not representative; dates only, no times):

| PR | First human review | Outcome |
|---|---|---|
| #28568 LazyFrame bytes serde, Codex disclosed | 1 day (ritchie46) | merged in 1 day |
| #30575 perf merge-join, Claude Code disclosed | 1 day (dsprenkels) | merged in 1 day |
| #30785 perf pushdown, AI disclosed | 2 days (nameexhaustion) | merged in 2 days |
| #28724 perf wide frames | 0 days (orlp) | merged in 33 days |
| #29209 perf slice pushdown | 0 days (nameexhaustion) | merged in 14 days |
| #28137 perf group-by | 2 days (orlp) | closed with a link to the first-time rules |
| #30092 | 1 day (orlp) | closed with a link to the first-time rules |

- 81 merged PRs carry both `first-contribution` and `rust`; 7 `first-contribution` + `performance` PRs were closed unmerged. VERIFIED.
- No CLA or DCO found in the contributing guide. MIT licence.
- PR title: conventional commit, e.g. ``perf: ...`` with a capital letter after the tag. The template asks for the screenshot and an AI statement.

## 9. Effort, hardware, GSoC
- **Effort (human): 3-5 days.** Roughly 1-2 for the first build and `make test`, 1 to learn the serde path, 1 for code and tests, 1 for benchmarks and review. INFERRED.
- **Hardware:** docs recommend at least 8 GB RAM for the build. No GPU. An otherwise idle 15 GB machine should do; not tried. A run over 4 GiB needs more.
- **GSoC:** Polars is not listed as an organization in 2024, 2025 or 2026 (Google's API; NumFOCUS is listed all three years). No Polars project under NumFOCUS was looked for. No verified route.

## 10. Why it might be rejected
- Maintainers called it "very low priority" and may not spend review time.
- LoicEm may still want it, or a core developer may fix it in minutes once the cause is posted. Explaining the cause on the issue could itself end the opportunity.
- A small change may read as trivial for a performance portfolio.
- Peak memory could get worse if only option A is done.
- Missing screenshot, undisclosed AI, or AI-written prose would get it closed.
- Maintainers may prefer option C or a wider serde clean-up.

## 11. Score
| Criterion | Score | Reason |
|---|---|---|
| User impact | 7/18 | Real, default pickle path, but only for LazyFrames holding large in-memory data |
| Performance benefit | 12/15 | Regression measured across releases; fix shown in a model, not a patched build |
| Technical depth | 5/12 | Serde and wire format; small |
| Maintainer demand | 6/12 | Accepted, optimization acknowledged, but "very low priority" and no agreed design |
| Reproducibility | 10/10 | Deterministic byte counts |
| Feasibility | 8/10 | Small change; first Polars build is the main cost |
| Ownership | 3/8 | One-off; `Buffers` is a natural follow-up |
| GSoC | 1/7 | No verified route |
| Portfolio | 4/5 | Clear story: bisected regression, bytes as proof |
| Reviewability | 3/3 | Small and local |
| **Subtotal** | **59** | |
| Penalty: unclear maintainer interest | -2 | P-low |
| Penalty: competing interest | -2 | LoicEm's unanswered offer |
| Penalty: compatibility risk | -1 | Tested on released wheels; Cloud consumers unknown |
| **Total** | **54** | |

**Confidence: high** on cause, regression and Rust-reader compatibility. **Medium** on final speed-up and memory (no patched build) and on maintainer appetite.

## 12. Remaining field index
- **Problem and user impact:** pickling a LazyFrame that holds a large in-memory frame. INFERRED users: multiprocessing, distributed schedulers, and Polars Cloud, whose `prepare_cloud_plan` uses the same serializer (VERIFIED, `polars-plan/src/client/mod.rs`). File-backed scans do not embed data and are unaffected.
- **Relevant files:** `polars-plan/src/dsl/{serializable_plan,plan,scan_sources}.rs`, `polars-core/src/serde/df.rs`, `polars-utils/src/{pl_serialize,chunked_bytes_cursor}.rs`, `polars-buffer/src/buffer.rs`, `py-polars/tests/unit/lazyframe/test_serde.py`.
- **Proposed investigation:** build main in release mode, apply B, compare against 1.35.2 for time and peak RSS, choose the chunk size from that data.
- **Related PRs:** #24852 (frame dedup), #25190 (origin), #20641 (earlier DataFrame fix), #28568 (Buffers), #25780 (determinism), #31740 (open, nearby).
- **Correction to the first wave:** "new writer to old reader breaks unless the format version changes" is wrong for 1.36.1 and 2.2.0.
