# vortex-12071 - Dictionary-shaped takes decode every row of FoR, ALP and ZigZag values

Repository: `vortex-data/vortex`. Issue: https://github.com/vortex-data/vortex/issues/12071
Checked 2026-12-24 23:37 to 2026-12-25 00:39 UTC. Code read, built and measured at `dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1`, which was the tip of `develop` when fetched. Python probes: `vortex-data` 0.99.0 wheel.
Labels: VERIFIED (fetched or read this session), MEASURED (run by me on a shared VM), INFERRED, HYPOTHESIS, UNVERIFIED.
Scripts and raw results: `/home/user/Oss/oss-engineering/investigations/vortex-12071/`

## Verdict

**Available, real and cheap to fix, but production impact is small.** It is a good first contribution to Vortex, not a flagship result.

1. MEASURED: decoding the values first is about 2x faster for FoR, ZigZag and plain ALP, and 8-17x faster for ALP with exceptions and ALP-RD, at 16 rows per value. With bit-packed codes, the form the writer produces, the simple cases drop to about 1.5x.
2. VERIFIED: **the main path already decodes once.** Dictionary *layouts* wrap the values in `Shared` (V1 scan) or `SharePlan` (V2 scan), and the DuckDB exporter caches decoded values.
3. MEASURED: in default-written TPC-H and TPC-DS files, 4 of 174 columns contained a Dict over FoR values that reaches this code. **None contained a Dict over ZigZag, ALP or ALP-RD values.** The 8-17x cases were never seen in a written file.
4. MEASURED: low-cardinality 2-decimal floats are written the other way round, as `ALP(Dict(codes, ints))`. The issue's fix does not touch that shape.
5. MEASURED: a 22-line prototype (one opt-in constant plus one test in `TakeExecuteAdaptor`) gives the gain, and 2,644 existing tests pass with it.

Points 3 and 4 are not on the issue. Posting them with the ratio table is the most useful thing the human can do first.

**Corrections to the first-wave report:** its 16x patched-ALP figure reproduces, but I found no writer path that produces that shape. Its guess that `Patches::take` causes the cost is confirmed by profile.

## 1. Status

| Item | Finding |
|---|---|
| State | VERIFIED: no comments, no assignee, no labels, "No branches or pull requests", project status "Backlog". Listed as open in the issue search. |
| Author / date | VERIFIED: lwwmanning (Will Manning, TSC chair per CONTRIBUTING.md), 2026-11-25. Body says "Generated with Claude Code". |
| Willingness to contribute | None stated by anyone. |
| Origin | VERIFIED: PR #12048 carried a ZigZag-only guard, `indices.len() > array.len()`. Review asked to drop it or land it with its own benchmark first. It was dropped and this issue opened. |
| Epic | VERIFIED: #11890 (open) lists as an open question whether to decode centrally in `TakeExecuteAdaptor` or per encoding, and at what ratio. |

Key quotes (VERIFIED through the WebFetch summariser): "Nobody has measured what this costs in time or memory."; "should the rule live once in `TakeExecuteAdaptor` as an opt-in, or in each encoding's kernel?"; "Is `indices.len() > array.len()` the right test, or should the rule use a ratio of codes to values?"

**Searches for competing work (VERIFIED, no competing PR found):**
- PRs for `12071` and `"#12071"`: only unrelated old PRs.
- PRs for `TakeExecuteAdaptor`: 8, all merged, none implementing this.
- PRs for `take FoR ALP ZigZag`, `dictionary values decode once`, open `take dict`.
- Open PRs of lwwmanning (16) and of `vortex-claude[bot]` matching `take` (6): none on this.
- Commit history of `dict/take.rs` and `dict/vtable/mod.rs`: no indirect fix. Newest `take.rs` change is #12944 (Dec 8).

GitHub search is loose, and WebFetch summarises pages, so absence is not proof.

**Adjacent work to avoid colliding with:**
- #12625 and #12619 (gatesn, drafts): how V2 scan shares decoded dictionary values.
- #12434 (lwwmanning, open): how numeric dictionaries are chosen. It could change how often this shape is written.
- #12577 (Patched codes), #13656 (Dict comparisons), #11906 (blocked FoR kernels).

## 2. Policy

Class: **disclosure_required**. VERIFIED, verbatim:

- [CONTRIBUTING.md](https://github.com/vortex-data/vortex/blob/develop/CONTRIBUTING.md): "The Vortex project permits and embraces AI-assisted contributions. Contributors should disclose usage of conversational or agentic AI tools in the PR description."
- Same file: "Start a discussion by creating or commenting on a GitHub Issue (unless it's a very minor change)." There is no claim or assignment command.
- [docs/project/contributing.md](https://github.com/vortex-data/vortex/blob/develop/docs/project/contributing.md): "Write the issue in your own words." and "A human is accountable for all actions taken by an agent operating under their authority." Agent-opened PRs need two human reviewers; a PR opened by a human needs one.
- [AGENTS.md](https://github.com/vortex-data/vortex/blob/develop/AGENTS.md): "When a change comes with a benchmark that shows its effect, land the benchmark first".

**First public step for the human:** comment on #12071, in their own words, with the ratio table, the file census and a proposed placement, and ask whether a benchmark PR followed by a central opt-in is welcome. Then wait for an answer before the behaviour change.

**An assistant may** help with code, tests, benchmarks and drafts, disclosed in the PR. **It may not** sign the DCO, merge or approve. Every commit needs `Signed-off-by` with the human's real name and email, matching the author.

## 3. Reproduction

Machine: 4 vCPU shared VM, load average 9-23, one pinned core, x86-64 with AVX2/AVX-512, 65,536 rows. Times are the best of 201 iterations per run, then the minimum over 3 baseline and 2 prototype runs. **Timings are indicative.** The BitPacked control should read 1.00 and ranged 0.77-1.14, so treat differences under about 25% as noise. Allocated bytes are deterministic.

### Baseline against prototype `Dict::execute` (MEASURED, uniform u32 codes)

| Values encoding | 256 rows/value | 16 | 4 | 2 | KB allocated at 16 (base / prototype) |
|---|---|---|---|---|---|
| FoR(BitPacked) | 1.78x | 2.27x | 1.65x | 1.62x | 561 / 559 |
| ZigZag(Primitive) | 1.84x | 2.15x | 1.67x | 1.56x | 526 / 559 |
| ALP, no exceptions | 1.88x | 2.23x | 1.52x | 1.26x | 526 / 559 |
| ALP, 0.4% exceptions | 4.6x | 11.3x | 6.7x | 5.3x | 1586 / 559 |
| ALP, 2% exceptions | 15.6x | 12.9x | 8.2x | 6.3x | 1621 / 559 |
| ALP-RD | 18.3x | 10.0x | 8.6x | 4.4x | 1755 / 569 |
| Widen(Primitive) | 1.10x | 1.18x | 0.87x | 0.87x | 789 / 559 |
| BitPacked (control) | 0.77x | 1.03x | 0.88x | 1.07x | 559 / 559 |

At one row per value or fewer the prototype does not trigger, and allocated bytes are identical to baseline.

### Codes variants at 16 rows per value (MEASURED)

| Values | uniform | skewed | 10% null codes | bit-packed codes |
|---|---|---|---|---|
| FoR(BitPacked) | 2.27x | 2.10x | 1.40x | 1.64x |
| ZigZag | 2.15x | 2.01x | 1.35x | 1.58x |
| ALP | 2.23x | 2.05x | 1.25x | 1.70x |
| ALP 2% exceptions | 12.9x | 14.9x | 8.1x | 10.5x |

In the same-binary comparison, bit-packed codes gave 1.41-1.52x for these three simple encodings.

**Absolute size (MEASURED):** FoR with bit-packed codes went from about 42 us to 26-29 us per 65,536 rows. That saves about 0.2-0.25 ns per row, or roughly 25 ms of CPU per 100 million rows. This is why query-level impact should be expected to be small.

### Where the crossover is (MEASURED, forced decode-first against push-down in one binary, run 1)

| Rows per value | FoR | ZigZag | ALP | ALP 2% exc. | ALP-RD | Widen |
|---|---|---|---|---|---|---|
| 2 | 1.72x | 1.68x | 1.46x | 7.0x | 5.4x | 0.98x |
| 1 | 1.56x | 1.36x | 1.16x | 5.3x | 4.0x | 0.89x |
| 0.5 | 1.44x | 0.68x | 0.63x | 3.0x | 2.6x | 0.56x |
| 0.25 | 1.21x | 0.46x | 0.43x | 1.5x | 1.4x | 0.30x |

### Answers to the issue's four questions

1. **Which is faster?** Decode-first, once rows outnumber values, for FoR, ZigZag, ALP and ALP-RD.
2. **Does it differ by encoding?** Yes. Exceptions make push-down far worse. Widen gains little and roughly breaks even at 2-4 rows per value. Delta already decodes first (`FULL_ARRAY_DECODE_RATIO = 8`); I did not measure it.
3. **Where should the rule live?** An opt-in in the adaptor works in 22 lines. The maintainers decide.
4. **Is `indices.len() > array.len()` right?** Yes for FoR, ZigZag, ALP and ALP-RD on this machine. Per-element decode costs K values against N rows, so the crossover should sit near 1 (INFERRED), and the data agree.

### Which written files contain this shape (MEASURED, `census.py`, default writer)

174 columns from TPC-H SF0.3 and TPC-DS SF0.2 tables:

| | Columns |
|---|---|
| Any Dict | 61 |
| Dictionary layout (values already shared) | 42 |
| Chunk-local Dict only | 19 |
| of those, values FoR | **4**: `part.p_retailprice`, `cs_ship_date_sk`, `cs_catalog_page_sk`, `c_last_review_date_sk` |
| of those, values ZigZag / ALP / ALP-RD | **0** |

Bare BitPacked values (10 columns) are already handled well. Synthetic columns with about 5,000 distinct signed integers did produce Dict over ZigZag.

VERIFIED reason chunk-local dictionaries appear at all: the layout writer probes only the leading rows (8,192 by default) and falls back if the compressor does not choose Dict there (`vortex-layout/src/layouts/dict/writer.rs:212`). INFERRED: columns with thousands of distinct values therefore end up chunk-local.

### Not done

- **No end-to-end or SQL measurement.** The full `vortex` crate build passed the 20-minute limit; the program is saved uncompiled in `not-run/`.
- No ARM, GPU or real customer data. No CodSpeed or callgrind counts.
- The full workspace test suite was not run.

## 4. Root cause

VERIFIED in source at `dbb05aa`:

- A take builds a lazy `Dict`, so a stored dictionary and a take are the same array. `TakeExecuteAdaptor::execute_parent` (`vortex-array/src/arrays/dict/take.rs:192`) offers the codes to the values' take kernel with no regard to how many there are.
- `FoR` (`encodings/fastlanes/src/for_/compute/mod.rs:24`), `ZigZag` (`encodings/zigzag/src/compute/mod.rs:28`), `ALP` (`encodings/alp/src/alp/compute/take.rs:15`), `ALPRD` (`encodings/alp/src/alp_rd/compute/take.rs:17`) and `Widen` (`vortex-array/src/arrays/widen/compute/take.rs:16`) gather encoded elements and re-wrap them. The result has N rows, all of which must then be decoded.
- The early return added by #12225 (`can_source`, `dict/block.rs:31`) covers only Primitive values.
- With exceptions, `Patches::take` picks `take_map` (`vortex-array/src/patches.rs:1362`): one hash lookup per row and two `u64` buffers sized for every row.
- If the kernel declines, `Dict::execute` (`dict/vtable/mod.rs`) already decodes the values and gathers. **Declining is the whole fix.**

MEASURED: `take_map` is about 64% of samples in the 2%-exceptions probe, even with the fast arm included in the profile.

Precedent inside the same file (VERIFIED): `Dict::append_to_builder` (line 264) already decodes the values first unless rows are at most 1/16 of values. So chunked arrays appended to a builder already avoid the problem; only the `execute` path has it.

**Confidence: high.** It would be falsified if the prototype did not change timings, or if a layout or export wrapper hid these arrays from `Dict::execute` in every real path. The first was tested. The second is partly true, which is the impact caveat.

## 5. Design options

| | Change | Benefit | Risk |
|---|---|---|---|
| **A** minimal | Guard in the FoR, ZigZag, ALP and ALP-RD kernels, as Delta and BitPacked already do | Same measured gain, no trait change | Repeats a rule four times; the author asked about avoiding that |
| **B** broader | `const DECODE_BEFORE_EXPANDING_TAKE: bool = false` on `TakeExecute`, tested once in the adaptor | Same gain, one place, other encodings unaffected | Adds to a public trait; needs agreement |
| **C** architectural | Cost-based choice covering `ALP(Dict)`, the scalar block gather and shared values | Reaches shapes that files really contain | Overlaps gatesn's and joseph-isaacs's work; too large now |

**Recommend B, after a benchmark-only PR, for FoR, ZigZag, ALP and ALP-RD. Leave Widen out** (little gain, and its module docs rely on eager gathering).

Improve the prototype before submitting: test the length *before* `evaluate_fallible_codes`. Today it can evaluate fallible codes, discard them and have `Dict::execute` evaluate them again.

**Workloads that could regress (INFERRED):**
- Many batches over the same values with rows only just above values: each batch decodes all values. The length test bounds this at about one extra value decode per row.
- Expanding takes whose consumer wants the result to stay encoded, the concern raised on #12048.
- ZigZag and ALP over Primitive allocate more near 1:1 (788 KB against 526 KB at 2 rows per value).

### Follow-up lead: `ALP(Dict)` (MEASURED, not on the issue)

The compressor writes 2-decimal floats as `ALP(Dict(codes, ints))`. For 65,536 rows, 3,000 values and no exceptions:

| | Primitive codes | Bit-packed codes |
|---|---|---|
| Today (block-fused) | 35 us | 42 us |
| Dict first, then ALP | 30 us | 39 us |
| Rewritten to `Dict(codes, ALP(ints))` | 20 us | 29 us |

So the rewrite is about 1.45-1.8x faster on this shape. It is only valid without exceptions, because ALP exceptions are positioned by row. HYPOTHESIS: the fused path loses because its gather loop (`dict/block.rs:126`) is scalar while the direct take uses AVX2. Raise it on the issue as a question; do not bundle it.

### Separate observation (MEASURED): float dictionaries are missed

A real-valued f64 column with 3,000 distinct values in 524,288 rows was written as ALP-RD at 3.76 MB. The same shape in i64 became a dictionary at 0.84 MB. `FloatDictScheme` on `develop` still estimates from a sample (`vortex-compressor/src/builtins/dict/float.rs`). lwwmanning's open #12434 addresses sampling in numeric dictionary choice, so **this is not available**. The reproduction could be offered there as evidence.

## 6. Benchmark strategy

What maintainers will expect (VERIFIED in AGENTS.md and `docs/developer-guide/benchmarking.md`):

1. **PR 1, benchmark only:** Divan with `mimalloc`, inputs from `with_inputs`, seeded data, each case **under 1 ms**, a `[[bench]]` entry and an updated count in `scripts/codspeed_bench_counts.json`.
2. **PR 2, the change,** stacked on it with `Stacked on #N`, so CodSpeed has a baseline.

Suggested cases: 16,384 rows; rows per value of 64, 4, 1 and 0.5; FoR(BitPacked), ZigZag, ALP, ALP with exceptions, ALP-RD; bit-packed and primitive codes. Keep to about 12 cases and include the 0.5 ratio to show no regression. `encodings/alp/benches/alp_chain_decode.rs` is the closest existing file. Post the full table as a comment and one headline line in the description.

Ask a maintainer to run the SQL suites (`action/bench-sql`) rather than claiming a query gain. Expect it to be flat.

## 7. Correctness

**Invariants to keep:**
- Same values, nulls, length and dtype, including nullability from nullable codes.
- Errors: a take from an empty array with a non-null index, and fallible codes, must still fail; a value that no row uses must not cause a failure (#12354, #12351, #12710). `has_fallible_scalar_fn` is checked before the new test.
- Non-expanding takes, and Sparse, RunEnd, Sequence and Chunked, keep push-down.
- Constant and min/max statistics should survive. The nullable decode path appears not to call `propagate_take_stats` (UNVERIFIED effect; check it).

**Existing tests (MEASURED with prototype B):** `vortex-alp` 236, `vortex-fastlanes` 1,250 and `vortex-zigzag` 47 library tests all pass. In `vortex-array`, the 1,111 tests matching `take dict widen` pass.

**Tests to add:** expanding takes for each opted-in encoding with nullable codes, nullable values, exceptions and unreferenced values, preferably one Hegel property test comparing against the decoded array; and one check that an expanding take of a non-opted encoding still pushes down. Current take-conformance cases use small inputs, so add larger ones.

## 8. People and process

- VERIFIED: no CODEOWNERS file. Recent changes to these files came from lwwmanning, robert3005, joseph-isaacs, gatesn and connortsui20. robert3005 reviewed #12048.
- DCO required, no CLA. One `changelog/*` label required. Imperative title of at most 72 characters. Description is 1-3 sentences of why, no headings. External CI runs need approval.

**Sample: 6 merged performance or benchmark PRs by people outside the core names I excluded** (some may still be regulars or employed on Vortex; GitHub showed dates, not times):

| PR | Opened | First human review | Merged |
|---|---|---|---|
| #13507 MichaHoffmann | Dec 17 | same day | Dec 21 |
| #13231 g4lb | Dec 14 | next day, approval | Dec 15 |
| #12947 ChristopherWirt | Dec 8 | same day, asked to split out the benchmark | Dec 11 |
| #12946 ChristopherWirt (benchmark only) | Dec 8 | same day, asked for cases of 1 ms or less | Dec 9 |
| #12893 palaska | Dec 7 | same day | Dec 7 |
| #12509 ivan-kiselev | Dec 1 | same day | Dec 1 |

Selection bias: all six merged. Counter-examples: three human PRs opened Dec 22-23 (#13635, #13649, #13664) were still open, two of them confirmed without review. #13379 was closed unmerged on Dec 18.

## 9. Effort, hardware, GSoC

- **Effort: 4-6 human days.** One to read the executor and dict code, one for the benchmark PR, one or two for the change and tests, one or two for review.
- **Hardware:** the current machine is enough. An ARM machine would help confirm the ratio. Workspace-wide builds are slow here.
- **GSoC:** VERIFIED by the first wave from Google's list: no Vortex organisation in 2024-2026. My web search found no 2027 sign. Vortex is a Linux Foundation project, and the Linux Foundation was a 2026 umbrella, but no Vortex project under it is known. Treat as no route.

## 10. Why it might be rejected

- "This does not show up in any query." It probably will not, and the census says why.
- "We will do it ourselves." The author opened a dozen related PRs in the same week, and an agent bot also works in this repository. It could be closed in an afternoon.
- They may prefer to fix it through shared canonical values (#12625) or by changing the compressor (#12434).
- An expanding take would no longer return an encoded array. That objection already stopped the first attempt.
- Bundling the benchmark with the change, or adding Widen without evidence, invites a send-back.

## 11. Proposed score

| Criterion | Score | Reason |
|---|---|---|
| Production impact | 5/18 | Default scans already decode once; 4 of 174 benchmark columns affected |
| Measured benefit | 9/15 | Strong, repeatable microbenchmark; no query-level evidence |
| Technical depth | 7/12 | Executor and encoding internals, small change |
| Maintainer demand | 9/12 | Written by the TSC chair, but design still open |
| Reproducibility | 9/10 | Reproduced over several runs with a working prototype |
| Feasibility | 9/10 | Fits this machine |
| Ownership potential | 6/8 | Clear path into dict, ALP and block execution |
| GSoC | 1/7 | No known route |
| Portfolio | 3/5 | Good story about measuring reach, modest headline |
| Reviewability | 3/3 | Two small PRs |
| **Subtotal** | **61/100** | |

Penalties: -3 for the open design question and likely "no visible query effect" (unclear maintainer interest in the size of the win). **Net 58.** No policy conflict.

Confidence: **high** on cause, fix and status; **medium** on impact, which rests on synthetic benchmark data; **low** on how long it stays unclaimed.

## 12. Next steps

1. Human re-checks the issue for new comments or PRs.
2. Human posts the comment described in section 2.
3. On a positive reply, open the benchmark PR, then option B.
4. If the maintainers prefer another route, offer the census and the `ALP(Dict)` numbers as input. They are useful either way.
