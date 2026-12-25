# Verification of vortex-12071 (independent skeptic)

Run 2026-12-25 00:41-01:00 UTC. `develop` was still `dbb05aa` (checked twice with `git ls-remote`), so the dossier's source references are current.
Labels: VERIFIED = fetched, read or measured in this session. GitHub pages were read through the WebFetch summariser.

## Verdict: confirmed, with corrections

The status, root cause and microbenchmark hold. Impact is as small as the dossier says. The dossier missed one important open PR (#12823), and its headline ratios are higher than the ratio for the shapes that real files contain.

## a. Availability

- VERIFIED: #12071 is open with no assignee, labels, comments or linked PR.
- VERIFIED: no fix in the last 35 commits under `vortex-array/src/arrays/dict` or the last 30 under `encodings/alp/src`.
- New searches: PRs with `dict` in title, `take` in title, open `dictionary values decode`, `patches take`, `ALPRD take`, open `more indices than`, PRs mentioning 11890, the 25 newest PRs, open PRs of vortex-claude[bot] (24) and joseph-isaacs (first 25 of 99), issues `dictionary take decode`. No PR implements this for FoR, ZigZag, ALP or ALP-RD. Only first result pages were read.
- **Missed: [#12823](https://github.com/vortex-data/vortex/pull/12823)** (joseph-isaacs, open since Dec 4, last commit Dec 15, no human review). I read its head `dbfc5b5`. It adds the same rule to one encoding, `Patched`, inside that encoding's kernel (`vortex-array/src/arrays/patched/compute/take.rs`):
  `if indices.len() > array.len() { return Ok(None); }`, commented "Decode the table once and let the ordinary gather handle the larger output."
  Its FoR take kernel is unchanged, so it does not take this work. It does show a core maintainer choosing the per-kernel placement (option A) and the plain `>` test, which are two of the issue's open questions.
- Missed, smaller: [#10422](https://github.com/vortex-data/vortex/pull/10422) (merged Nov 29) decodes referenced rows once for OnPair and FSST takes with an in-kernel ratio. [#12674](https://github.com/vortex-data/vortex/pull/12674) (open, labelled stale) fuses `ALP(Dict(BitPacked))`, which overlaps the dossier's `ALP(Dict)` follow-up lead.

Label: nobody owns it, but use **ask_first**. Placement and ratio are open questions and a maintainer has a parallel PR.

## b. Evidence

- Rebuilt the baseline probe from the dossier's sources in release mode and ran it once in full. In-binary push-down against decode-first at 16 rows per value, uniform codes: FoR 2.23x, ZigZag 2.18x, ALP 2.28x, ALP 0.4% exceptions 11.6x, ALP 2% exceptions 13.7x, ALP-RD 10.5x, Widen 1.29x, BitPacked control 1.02x. Bit-packed codes: FoR 1.52x, ZigZag 1.52x, ALP 1.43x. Allocated bytes match the dossier (for example FoR 561035, ALP-RD 1755340).
- Rebuilt the prototype in a separate clone. It triggers only above 1 row per value; allocated bytes at 1 and 0.5 are identical to baseline.
- **Cross-binary ratios are confounded.** In my run the BitPacked control itself moved 1.27-1.34x between the baseline and prototype binaries. Quote the in-binary ratios (control 0.98-1.02x), not the baseline-against-prototype table.
- **Gap: the real shape was not measured.** I re-read 3 of the 4 census columns (`p_retailprice`, `cs_ship_date_sk`, `cs_catalog_page_sk`). All have nullable dtypes, mostly bit-packed codes, and FoR values with a global reference. I added that case (FoR, same binary, two runs): codes with 0.5% nulls 1.39-1.41x, nullable dtype with all valid 1.54-1.55x. About 14 us per 65,536 rows, or 0.2 ns per row. The 2.2x figure needs unpacked non-nullable codes.
- Checked a possible hole: files show `fastlanes.for.v2`, and the FoR take kernel declines for blocked references. The in-memory id is always `for.v2`; the three columns print `global_reference`, so they do reach the slow path. Files written with blocked references would not.
- Root cause VERIFIED in source: `TakeExecuteAdaptor::execute_parent` has no length test, and `Dict::execute` decodes the values when the kernel declines. `take_map` leads the saved profile.
- Statistics: by reading, `propagate_take_stats` runs in `Dict::execute` only on the `can_source` branch, which needs non-nullable codes and values. So the nullable path, which is the real-file path, would lose the propagated constant and inexact min/max statistics. The dossier left this unverified. It needs handling or a test.
- The prototype diff also enables Widen, which the dossier recommends leaving out. Its 2,644 passing tests are for that variant. I did not rerun tests.
- Not checked: the full census, the V2 `SharePlan` claim, any end-to-end query.

## c. Maintainer interest

- For: lwwmanning wrote the issue; epic #11890 repeats the question; #12823 uses the same rule.
- Against: backlog, no reply in a month. On #12048 the review also said "ZigZag decode is one shift and one xor per value, so the saving is likely small." The dossier omits this. The measured ZigZag result (1.5x with bit-packed codes, 2.2x without) answers it at microbenchmark level only.
- The same review objected that "an expanding take no longer returns a ZigZag array". Options A and B both have that effect.
- joseph-isaacs alone has 99 open PRs, so review delay is a real risk that the dossier's merged-only sample hides.

## d. Policy

No conflict. The AI-disclosure, DCO and benchmark-first statements match the repository. "Write the issue in your own words" is written for tracking issues and epics, not comments; following it for the comment is still sensible. The first step (comment, then wait) is right, but it should cite #12823 and ask about placement.

## e. Scores

| Criterion | Dossier | Mine | Why |
|---|---|---|---|
| Impact | 5 | 4 | Main paths already decode once; 4 of 174 synthetic-benchmark columns |
| Benefit | 9 | 7 | 1.4-1.55x on the real shape; the 10x cases were not seen in files |
| Depth | 7 | 6 | Small guard once agreed |
| Demand | 9 | 7 | Maintainer asked the question, no agreed direction, no reply |
| Reproducibility | 9 | 9 | Reproduced independently |
| Feasibility | 9 | 9 | Fits the machine |
| Ownership | 6 | 5 | Several maintainers are active in the same files |
| GSoC | 1 | 1 | No route found |
| Portfolio | 3 | 2 | Modest headline |
| Reviewability | 3 | 3 | Two small PRs |
| Subtotal | 61 | 53 | |

Penalty: -3, unclear maintainer interest (placement, likely no visible query effect). **Net 50.**

## Corrections to apply

1. Add #12823 to the dossier and to the human's comment. Present A and B neutrally, or lead with A, instead of recommending B.
2. Lead with 1.4-1.55x for FoR on the real shape. Mark 2.2x as unpacked non-nullable codes and 8-17x as never seen in a written file.
3. Quote in-binary ratios only.
4. Handle statistics on the nullable path; drop Widen from the prototype and rerun the tests.
5. Address the "saving is likely small" remark and the "no longer returns a ZigZag array" objection directly.

Housekeeping: I fetched three PR heads into `/home/user/upstream/vortex-data__vortex` and removed the refs afterwards; the checkout is unchanged. My builds were in a scratch directory and are deleted.
