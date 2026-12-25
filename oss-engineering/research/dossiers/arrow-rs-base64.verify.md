# Verification: arrow-rs-base64 (apache/arrow-rs #11082)

Verifier run 2026-12-24 23:59 to 2026-12-25 00:10 UTC. Verdict: **WEAKENED**. The defect and its measurements are real. The case for doing the work is weaker than the dossier says, mainly because the dossier missed the `minify` kernel. Availability stays **ask_first**.

## Most important miss: `minify` (merged 2026-12-23)
- VERIFIED: PR #12184 "feat(arrow-select): add `minify` kernel to drop unreferenced buffer data" (adriangb, reviewed by Jefffrey) is merged; the PR list dates it Dec 23, 2026. The kernel is present in the dossier's own pinned clone, `arrow-select/src/minify.rs`.
- VERIFIED (doc comment there): it gives every null row of a byte array an empty range and copies only the referenced range when the allocation is oversized. That is the dossier's option C as a caller-invoked kernel. The dossier says C is "not justified by known usage" and never mentions minify.
- MEASURED (my copy of the harness; load about 17, times indicative, bytes counted). Calling `minify` and then the unchanged kernel removes nearly all of the cost:

| Case | current | minify + current | dossier prototype |
|---|---|---|---|
| encode, 99% hidden, 1,024 B: bytes allocated | 22,478,964 | 495,976 | 269,484 |
| same, time | 31,276 us | 211 us | 105 us |
| decode, 22 MiB parent in 256 slices: bytes allocated | 5,907,706,880 | 50,425,916 | 25,195,520 |
| same, time | 488 ms | 26.7 ms | 22.4 ms |

- Follow-ups are active: #12889 (drop data of hidden rows), #12890, #12896, #12897, all open, Dec 23-24, by adriangb. None touches base64.
- INFERRED: a reviewer can fairly answer "call minify first". An in-kernel fix is still defensible, because an oversized output buffer is a local flaw and callers should not need to know, but the PR must address this.

## a. Availability
- VERIFIED: #11082 is open, with no assignee, labels, comments or linked PR. The reporter offers a PR for encode and decode. Issue search for 11082 returns only the issue itself.
- PR search `b64_encode OR b64_decode OR base64.rs`: 17 results, 0 open. Open PRs matching `arrow-cast`: 27, first 25 read, none relevant. Open PRs matching nulls/offsets/binary since 2026-09-14: 113, first 25 read, none on base64.
- The 19 commits to base64.rs match the dossier; none is a fix. Upstream HEAD is still the pinned SHA.
- New check, reporter's fork (`git ls-remote` plus branches page): no base64 branch and no `arrow-cast/benches/base64.rs` on its main; `base64.rs` there is identical to upstream. The fork's main was synced with upstream on Dec 22, 2026.
- That sync is weak evidence that the reporter is still around, so the dossier's "probably dormant" should be dropped. `involves:yongster updated:>2026-11-15` returns only #11083.
- 12 of the reporter's 13 issues are closed; #11082 is the only one left open. On #11084 they commented `take` before working; they have not done so here.
- Correct label: ask_first.

## b. Evidence
- Rebuilt the harness from a copy (release, locked, 7m20s) and re-ran `equiv`, `slices`, `retained`, `overflow`. I did not re-run `nulls`, the jemalloc/mimalloc builds, `perf` or the census; I read their stored output.
- Byte counts are identical to the dossier's. 840 equivalence cases pass. Retained output 2,817 vs 12 MiB with equal RSS on glibc. The overflow panic reproduces.
- Slice times, 256 slices, current vs prototype: 22 MiB 411 vs 25 ms; 44 MiB 63 vs 53 ms; 88 MiB 98 vs 119 ms. Same pattern as the dossier, including no time benefit for large parents.
- Added check: invalid base64 in a valid row gives the same error text in the current kernel and the prototype.
- Root cause confirmed by reading base64.rs at the pin.
- Limits on what this shows:
  - All inputs are synthetic. Hidden payloads are made with `nullif`; no real pipeline was shown to feed either case to these kernels.
  - The large slice numbers are bytes requested, not memory touched. RSS is unchanged on glibc and jemalloc; only mimalloc showed growth.
  - Decode with hidden nulls gains only through allocation, since null rows were already skipped.
  - Several null timings are noise. Example: encode, compact, 10% null, 1,024 B went 10,029 to 13,775 us with identical bytes.
  - The upstream test suite was not run against a patch (the dossier says so).

## c. Maintainer interest
- No maintainer has commented on #11082.
- Signals against, not in the dossier:
  - On #10324 Jefffrey said he found no downstream usage of `b64_encode` in DataFusion (page summary). The likeliest reviewer already knows usage is low.
  - On the reporter's #10800, alamb questioned changing filter/take/coalesce heuristics and pointed to caller-side `gc()`.
  - On #9970 (`cleanup_non_empty_nulls`, closed as stale) comphead expected cleaning not to be needed in usual circumstances; alamb and Jefffrey preferred one general minify kernel to many specific ones.
- These concern other kernels, so they are not a rejection of this fix. I found no "won't fix" on it.
- Issue #12325 (overflow audit, Rich-T-kid, unassigned) lists arrow-cast "Base64 conversion". The dossier's i32 overflow panic falls in that scope. Coordinate there too.

## d. Policy
- Quotes from AGENTS.md checked at the pin: accurate. Disclosure required, no exclusion.
- The first step is right: a personal comment asking yongster, then `take` only after hand-over.
- Underplayed: AGENTS.md says that if ownership cannot be verified, stop "before starting work, not just before submitting a PR". `harness/src/kernels.rs` already holds a near-complete fix. Keep it private, do no more implementation before the answer, and do not present it as a claim on the work.
- The comment should also ask whether the in-kernel change is still wanted now that `minify` exists.

## e. Scores
| Criterion | Dossier | Verifier | Why |
|---|---|---|---|
| Impact | 2 | 1 | one published encode caller, no decode caller, and a workaround now exists |
| Benefit | 9 | 6 | large on synthetic input; bytes requested mostly not RSS; no time gain at 44 MiB and above on glibc |
| Depth | 4 | 3 | buffer sizing and a null branch |
| Demand | 2 | 2 | no maintainer has spoken |
| Reproducibility | 10 | 10 | confirmed |
| Feasibility | 9 | 9 | |
| Ownership | 2 | 1 | one small module |
| GSoC | 0 | 0 | not re-checked |
| Portfolio | 2 | 1 | |
| Reviewability | 3 | 3 | |
| Subtotal | 43 | 36 | |

Penalties: unclear maintainer interest -5; reporter's outstanding PR offer -4. Net 27 (dossier 35). The minify overlap is reflected in the scores, not charged again.

## Recommendation
Do not select as a main contribution. If used as a warm-up, lead with option A (size the decode buffer to the offset span): one line, no new branch, and it stands without the hidden-null argument.
