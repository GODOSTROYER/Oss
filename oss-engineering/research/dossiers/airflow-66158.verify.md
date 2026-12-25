# Verification of airflow-66158

Checked 2026-12-24 23:49 to 2026-12-25 00:00 UTC. `main` was still `7e1891b9daf8131ab3ed29ee3f72fef916b64dd3` (git fetch).
GitHub pages were read through a summarising fetcher. PR code was read from `refs/pull/N/head`.

## Verdict: weakened

- The core claims about #66158 hold: the scan is quadratic, it is unfixed on `main`, and it does not cause the lost logs. "Ask first" is right.
- The dossier's main recommendation (do #71721's key cache first) rests on a wrong link. The regex cost it measured **did not exist in 3.2.0**, the release #71721 reports on.
- #66158 scores lower than proposed: 34, not 41.

## a. Availability

VERIFIED:
- #66158: open, unassigned, 4 comments, no linked PR, no maintainer comment.
- `is:open make_buffered_socket_reader` returns only the issue itself.
- Other open-PR searches: `quadratic` (5), `newline large log line` (1), `triggerer log socket drain` (4). None is on the scan.
- 35 newest commits to `supervisor.py` (Oct 6 to Dec 24): only #76423 plausibly concerns the reader, and the scan is unchanged at `:2950`.
- I read the reader function at the head of 12 open PRs: 79253, 78403, 79420, 78617, 77232, 78567, 79694, 79090, 74562, 77349, 79496, 77873. All still scan from offset 0 with 4 KiB reads.
- korex-f (author of #71669) has two open PRs from December, so asking first is sensible.

Missed by the dossier, adjacent only:
- https://github.com/apache/airflow/pull/77349 (draft, supervisor.py `cleanup_sockets_after_kill`, approved by seanghaeli)
- https://github.com/apache/airflow/pull/79496 (triggerer drain on graceful stop)

## b. Evidence

First attempt was invalid for `main`. The directory name I chose already belonged to another agent, setup refused to write there, and Python fell back to the installed 1.4.1 wheel. The variant scripts failed loudly; the masking script ran against the release (39.9 us upstream, 22.9 and 17.7 cached). Everything below is from a second overlay, with import paths checked.

| Script | Result on `main` |
|---|---|
| `count_ops.py` (upstream and A only) | Identical counts: 4 MiB line scans 2,149,580,800 bytes, 4,194,304 with a cursor |
| `equivalence_fuzz.py` | 7,500 comparisons identical |
| `e2e_triggerer.py 3` | 5 MiB: 301 to 105 ms. 4 MiB: 181 to 59. 16 MiB: 2,183 to 267. 1 MiB: 31 to 27. 20k short lines: 691 to 648 (noise) |
| `lost_line_demo.py` | 64 KiB line, no gap: 0/5 for all variants. 0.5 s gap: 5/5 for all |

CPU figures are indicative; load average was 15 to 20 on 4 vCPUs.

- The root cause follows from the exact counts.
- The benefit is small at 1 MiB and clear at 4 MiB. "Above about 1 MiB" is fair but generous.
- The zero-gap loss test is a worst case (50 ms busy loop, `finished` sent at once). It shows a mechanism, not how often users hit it.

**New: #79253 fixes the loss for large lines.** The dossier left this open. I applied its triggerer diff to the pinned source and ran a modified loss demo (10 runs per cell, no gap):

| Line | `main` | `main` + #79253 |
|---|---|---|
| 64 KiB | 0/10 | 10/10 |
| 1 MiB | 1/10 | 10/10 |
| 4 MiB | 0/10 | 10/10 |

- Harness changes: register the log socket in `_open_sockets`, and remove it on close as the real `_on_socket_closed` does. Without the second change the run crashed with a bad file descriptor. That was my harness, not the PR.
- Not run: the PR's own tests, Breeze, or a real triggerer.

## c. Maintainer interest

- None for the scan. #71669 got one contributor review and no owner review. No design objection was found either.
- seanghaeli says he has no write access (#77349, Dec 20), so his approvals do not count as owner approval.
- Mild positive: hussein-awala, a triggerer code owner, opened #79516 and #79518 on Dec 21, both removing repeated scans, and merged #76024 ("Speed up ..."). That shows interest in performance work, not in this change.

## d. Policy

- No conflict found. Disclosure is required, and `AGENTS.md` line 197 bans agents as commit co-authors.
- `05_pull_requests.rst` lines 337-338 also say repeated disregard of the Gen-AI guidelines is treated as disruptive behaviour. The dossier does not mention this.
- The first public step (ask on #71669) is right. It is courtesy, not a rule.

## e. Siblings

### #71721 masking: the link to the issue is wrong

- VERIFIED: in 3.2.0, `should_hide_value_for_key` is one `strip().lower()` and a substring loop. No regex.
- The regexes came with #74840 (merged Oct 16, for 3.4.0, backport opened). #71721 was filed on Aug 17 against 3.2.0.
- So the key cache mostly removes a **later** cost. It cannot be presented as the fix for the reported 2.64x. That issue asks for a compact or legacy log mode and blames JSON record size.
- Measured with the 3.2.0 key check added as a variant (two passes, best of 5, us per line):

| Variant | Pass 1 | Pass 2 |
|---|---:|---:|
| `main` | 43.2 | 29.6 |
| 3.2.0 key check | 27.1 | 21.2 |
| Cache, frozenset key | 29.6 | 18.8 |
| Cache, cheap key (not safe as is) | 16.4 | 12.6 |

- The safe cache therefore gives roughly 3.2.0's cost back. The gain over `main` is real: 32 to 46% across my three runs on `main`.
- The better pitch is "#74840 added per-line cost; cache the answer", referring to #75232.
- #75232 needs a rebase. #73797 (Nov 10) added a check against `DEFAULT_SENSITIVE_FIELD_NAMES` inside the same function, so its cached helper would now drop behaviour.
- #77232 and #79694 do not change this function (compared with `main`). This closes a gap the dossier listed.
- Availability: ask first. giri-builds ticked "willing" and has no PRs. bhasker87 offered on Sep 8 and has no PR on it. olmaks has no open PRs.
- The 12.5 to 6.7 s task figure is the author's, and it includes a JWT shortcut the dossier would leave out.

### #69814 cached Dag

- Confirmed: #69815 was closed by the bot on Dec 24, ephraimbuddy's "looks sound" is there, and three Nov 3 comments are unanswered. `main` still deserializes every time.
- Nobody here has reproduced the benefit. Reproduce it before ranking.

## Scores

| Criterion | Dossier | Mine | Why |
|---|---:|---:|---|
| Impact | 5 | 3 | Only multi-MiB single lines |
| Benefit | 7 | 5 | About 3x, but on a rare input; nothing for ordinary lines |
| Depth | 4 | 3 | About 5 lines, already written once |
| Demand | 2 | 2 | |
| Reproducibility | 10 | 10 | |
| Feasibility | 9 | 9 | |
| Ownership | 4 | 3 | Prior author is active here |
| GSoC | 2 | 1 | No relevant route found; not rechecked by me |
| Portfolio | 2 | 2 | |
| Reviewability | 3 | 3 | |
| Subtotal | 48 | 41 | |
| Penalties | -7 | -7 | -4 prior author and symptom owned by #79253; -3 no maintainer interest |
| **Net** | **41** | **34** | |

Siblings, rough: #71721 about 48 (dossier 60); #69814 about 48 until its benefit is reproduced (dossier 56). I would not treat the order between them as settled.

## Not checked

Breeze, upstream tests, a real triggerer with a database, #69814's benchmark, dev-list threads, and the GSoC claims.
