# Verification notes: delta-kernel-3235

Independent check, 2026-12-25 00:41 to about 01:00 UTC. Dossier not modified. Labels: VERIFIED, MEASURED, INFERRED, UNVERIFIED.

**Verdict: weakened.** The defect, root cause and headline numbers hold. The dossier missed an open bug in the same code path, overstates the general benefit, and scores demand too high.
**Availability: ask_first (label is right).**

## Availability
- #3235 and #3233 are open, unassigned, with no comments and no linked PR (VERIFIED, issue pages).
- `main` is still `bfa35448`, and `incremental_scan/mod.rs` is identical to the clone (VERIFIED, ls-remote and raw file). None of the 18 commits listed for that file or the 16 for `log_replay/mod.rs` fixes this.
- New PR searches: `incremental_scan` (first 25 of 33), `check_and_record_seen` (7), `FileActionDeduplicator` (10), `clone key log replay` (first 25 of 55), `incremental memory` (first 25 of 80), `Box<str> OR Arc<str>` (10), `4683` (0), open `pruned incremental` (2), closed `perf` titles (first 25), DrakeLin involvement since Nov 1 (4), author qw33ha (4). No competing fix by title. Later pages were not read.

### Missed by the dossier
- **#4683** (jtuglu1, bug, Backlog, opened Dec 22, unassigned, no PR): https://github.com/delta-io/delta-kernel-rs/issues/4683. A filtered incremental scan drops a pruned re-add from `live_adds`, so it appears in neither `removes` nor `duplicate_adds`, and the consumer keeps stale partition metadata. It is about the same branch of the same visitor. The issue proposes either invalidating the base entry or rejecting that combination. The first option probably needs pruned keys surfaced (INFERRED), so the explicit "pruned adds" set in option A could help it, or its fix could change the state design first. The #3235 proposal must mention it.
- **#2913** (open, assigned to its author Jameson-Crate, Jul 13): https://github.com/delta-io/delta-kernel-rs/issues/2913. It covers adding incremental scans to the benchmarks. The dossier says only that no such benchmark exists. Ask before adding a criterion case; a heap test is separate.

## Reproduction
Rebuilt base and A1 from the dossier's harness and `apply_a1.py` in an isolated copy (release, 2 jobs, about 11 minutes). Interleaved runs.

| Case | Runs per variant | Held before `into_summary`, base to A1 | Allocations | Peak median (min) base | Peak median (min) A1 |
|---|---|---|---|---|---|
| 100k Adds, 100 commits | 30 | 30.63 to 15.31 MB | 262k to 162k | 52.6 (34.9) | 48.9 (22.6) |
| 10k Adds, 10 commits | 30 | 3.41 to 1.72 MB | 27.0k to 17.0k | 10.0 (6.6) | 9.6 (5.0) |
| DV replacements, 100k actions | 3 | 37.41 to 19.51 MB | 664k to 464k | 58.2 (44.0) | 24.7 (23.5) |
| 1 commit, 50k Adds | 3 | 15.35 to 7.69 MB | 122.6k to 72.6k | 18.5 | 10.9 |

- Held state and allocation counts match the dossier.
- **Peak on 100k/100 commits.** The dossier's three runs had A1 above base (123-152 against 34-110 MB). With 30 runs that ordering disappears: A1 is lower at min, quartiles, median and max (q1 27.9 against 43.8, q3 61.6 against 71.5). The spread is far larger than the median gain of about 4 MB. Do not claim a reliable peak reduction there; also do not say A1 has none.
- Harness checks: release build, correct API path, only the scan is counted. No confounder found in held state. "Held at end of stream" is the state's maximum, not process peak.

### Gap: predicate pruning
The dossier says this was not measured, but its "-50%" and "-38% allocations" read as general. I ran a std-only model (100k keys, no DVs, exact-size strings; hash calls include table growth). It is a model, not the kernel.

| Shape | Held base | Held A1 | Hash calls base | Hash calls A1 |
|---|---|---|---|---|
| No pruning | 30.65 MB | 15.32 | 529k | 315k |
| 90% of Adds pruned | 17.02 | 16.13 (-5%) | 339k | 519k (+53%) |
| Half Removes, 90% of Adds pruned | 23.83 | 15.72 (-34%) | 434k | 567k (+31%) |

The logic agrees: a pruned Add is stored once in base already, so only unpruned keys are saved. With a selective predicate A1 saves little memory and hashes more; it still removes the clone. Hash count is not CPU time.

Not re-run: the project's tests, the 1M case, `Box<str>`, A2, callgrind.

## Root cause
Confirmed by reading `incremental_scan/mod.rs` and `log_replay/mod.rs`. The clone goes to `seen_file_keys`, the original to `live_adds` or `removes`. The three-set claim is right: Removes ignore the mask, and each key is recorded once. Option A is logically equivalent.

## Maintainer interest
- No maintainer has replied on #3235. It is not among the 24 open "good first issue" items.
- #2192 is a real warning. scovich called it "_exactly_ the sort of complexity in the name of performance that kernel tries to avoid". The author's closing note also says allocators handle "these temporary small allocations", which bears directly on the per-row clone argument. The retained second copy is the stronger argument.
- #3774, the sibling perf PR, still has no human review, and its bot benchmark run failed before producing results.
- In favour: small perf PRs do merge (#4434, #4436, #4438 by Fokko in December; author affiliation not checked). Many others closed unmerged in the same list.
- DrakeLin appears in only four PRs updated since Nov 1, so tagging DrakeLin alone may get no answer. jtuglu1 filed #4683 and asked to review #4577 on Dec 22, and is the better person to include.

## Policy
- Read `AI_POLICY.md` and `CONTRIBUTING.md`. `restricts_autonomous` is right, and there is no exclusion. No DCO or CLA text found by grep in `.github`, `CONTRIBUTING.md` or `AGENTS.md`.
- Slightly underplayed: the policy asks authors to comment on parts of their own PR they are less sure of, and review of others' PRs affects priority. A real review of #4577 first is good advice.
- First step (a human comment with numbers and one design) is right, with #4683 added.

## Scores

| Criterion | Dossier | Mine | Why |
|---|---|---|---|
| Impact (18) | 5 | 4 | opt-in, short ranges, no consumer found |
| Benefit (15) | 9 | 7 | halving is real but unpruned only; peak gain unreliable |
| Depth (12) | 5 | 4 | one clone and three lookups |
| Demand (12) | 6 | 4 | rubric caps at 5 with no maintainer reply |
| Reproducibility (10) | 9 | 9 | reproduced exactly |
| Feasibility (10) | 9 | 8 | code easy; review and #4577/#4683 order are not |
| Ownership (8) | 5 | 4 | follow-ups are small |
| GSoC (7) | 1 | 1 | not rechecked |
| Portfolio (5) | 3 | 2 | small result |
| Reviewability (3) | 3 | 3 | about 45 lines |
| Subtotal | 55 | 46 | |

Penalties: -4 unclear maintainer interest; -2 overlap with #4577 and #4102; -1 unsettled pruned-Add semantics (#4683). **Total 39** (dossier 49).

## Corrections to apply
1. Add #4683 to the related work and to the first comment.
2. Qualify "-50%" as "for unpruned keys"; add a pruned case measured in the kernel.
3. Replace the 3-run peak statement with the 30-run distribution.
4. Include jtuglu1, not only DrakeLin.
5. Note #2913 has an assignee before proposing a benchmark.
