# Verification: karpenter-3744

Independent check, 2026-12-25 from 00:13 UTC. Labels: VERIFIED (fetched, read or run by me), INFERRED, UNVERIFIED.
GitHub pages were read through a summarizing fetcher; code and diffs come from git.

**Verdict: weakened. Availability stays `ask_first`.** The status facts, core call counts and root cause hold.
The benchmark plan, the "no RFC" claim and the scores do not. At the scale-in rates where API quota matters, the proposed core change saves little on AWS in the model.

## A. Availability: label is right
- #3744 still open, no assignee, no linked PR, one comment (`/triage accepted`). AWS #10048 the same, no comments. VERIFIED
- `main` is still 108290a0e8. Last 30 commits on `node/termination`, `nodeclaim/lifecycle` and `nodeclaim/garbagecollection`: none changes the interval. VERIFIED (git log)
- New searches: core PRs `requeueAfter` (24), newest 25 open by update, open `instance termination` (2), author ketanjani21 (11); AWS PRs `batcher` (first 25 of 35), newest 25 of 56 by AndrewSirenko. No competitor. VERIFIED
- Fork branches, which the dossier did not check: names on the AndrewSirenko, komer3 and ketanjani21 karpenter forks and AndrewSirenko's AWS fork. Only `api-batching` looked relevant; its head is the same commit as #10044 (SQS DeleteMessageBatch). No termination-poll branch visible by name. VERIFIED
- #3610 diff read: it changes only the failure rate limiter and says so in a code comment. It does not touch the 5 s success requeue. This upgrades the dossier's INFERRED to VERIFIED. It edits the same two controllers, so expect merge conflicts.
- #3256 RFC text read: it documents repeated `Delete` until NotFound as guarantee 7. I saw no stated interval. It does not own this work.
- Not checked: Slack, working group notes.

## B. Evidence
Re-run from copies of the scripts:
- `core-callcount`, baseline and overlay: identical tables to the saved logs (15 Deletes at 62 s, 63 at 302 s; prototype 12 and 21).
- `aws-batcher-sim` TestPolicies: same conclusions, but not identical. Example: main 468.4 against 469.4 DI/min, elapsed/4 439.0 against 439.6. The dossier's and README's "deterministic" is right for core and only approximate for the AWS simulation (differences under about 2%).
- Not re-run: TestSensitivity and the two envtest suites.

Root cause: supported. The 5 s constants, the state filter and the per-ID fallback are in the code as described.

Problems:
1. **The proposed AWS benchmark cannot show this change.** The dossier calls perfv2 `apiusage` (aws #10043) "the natural benchmark". The AWS KWOK EC2 client deletes the instance inside `TerminateInstances` (`kwok/ec2/ec2.go`), so nothing stays in `shutting-down` and there is no T-dependent polling. PR #10043 changes only counters there. This is the same limit the dossier noted for core's KWOK provider, but missed here. VERIFIED in code.
2. **The "live data point" (2.65-2.75 DescribeInstances per node) is not support for the EC2 mechanism.** It is a fake EC2 with no filter support. A missing ID there fails the whole batch with `InvalidInstanceID.NotFound`; the state filter plays no part. It says nothing about polling during shutdown.
3. **The headline range mixes policies.** "21-54%" fewer Deletes covers two designs. The recommended one (elapsed/4) gives 21% at 60 s in the simulation, 20% in the core harness at 62 s, and **0% at 32 s**. On AWS total calls it saves about 6% at 60 s. The issue's own 5-to-30 s count backoff gives about 3-4%, and at 300 s it is slightly worse than main (538 against 530). In fairness, at 10 nodes/min the savings are larger (count backoff 40%, elapsed/4 13%), but total calls are already low there (about 129/min).
4. AWS arrivals, latency and termination times are assumptions, as the dossier says. The result (about 469/min) is 4-8 times the issue's 60-120/min for the same 100 nodes/min. The gap is unexplained, and a maintainer will ask about it.
5. #2468 is about lingering Node objects caused by the instance's own termination time. The thread does not mention the poll. The dossier's inference that backoff would worsen it is reasonable, but it is an inference.

## C. Maintainer interest
- For: a maintainer wrote and accepted the issue. He also asked for provider "seams" in #3554.
- Against, missed by the dossier:
  - DerekFrank, listed as a likely reviewer, closed #2853 (configurable disruption polling interval) on Aug 3 and #2959 (DriftInterval) on Aug 25, both citing SCOPE.md on not exposing internal mechanics. #2914, the issue behind #2959, is linked from #3744.
  - Those were operator-facing settings. A provider-side seam differs, but option B must be presented strictly that way.
  - SCOPE.md also states a bias toward "Saying 'no' to changes that don't clearly demonstrate broad benefit". Our data shows little benefit on AWS.
- The issue has a second core request the dossier leaves out: let providers batch or spread per-NodeClaim checks such as `IsDrifted`. It is larger and would probably need an RFC (INFERRED).

## D. Policy
- AGENTS.md, the PR template (`.github/pull-request-template.md`) and the Kubernetes ban on AI co-author trailers are as quoted. No exclusion.
- **"Option A needs no RFC" is not established.** The dossier cites two RFC triggers and omits the third: user-visible changes to how Karpenter "schedules, provisions, disrupts, or repairs nodes". Dead nodes lingering up to 30 s longer could qualify. Maintainers decide; ask in the first comment. There is no `needs-design` label today.
- First step (human comment, then `/assign` only on a yes) is right. FEATURE_LIFECYCLE.md also encourages the working group meeting.

## E. Scores

| Criterion | Dossier | Mine | Why |
|---|---|---|---|
| Impact | 8 | 6 | Default path, but no user report blames this poll and it matters only in large scale-ins |
| Benefit | 5 | 3 | Recommended option: 0-21% of Deletes at usual durations, about 6% of AWS calls, with slower cleanup |
| Depth | 5 | 4 | A few lines in two controllers |
| Demand | 7 | 6 | Accepted, but no agreed design |
| Reproducibility | 9 | 8 | Core part solid; AWS part is a model |
| Feasibility | 9 | 8 | Easy to write; no available benchmark shows it end to end |
| Ownership | 5 | 4 | The maintainer is working through this list himself |
| GSoC | 1 | 1 | Not re-checked |
| Portfolio | 3 | 2 | Small result |
| Reviewability | 3 | 3 | |
| **Subtotal** | **55** | **45** | |

Penalties: unclear direction -3; slower node and finalizer cleanup -3; overlap with the maintainer's own work -2. **Total 37.**

## Recommendation
Do not select this as a main performance contribution. Use it, at most, as a data comment by the human.
The stronger lead is the AWS per-ID re-describe of terminated instances, in aws/karpenter-provider-aws. It needs its own dossier and availability check, and one real EC2 measurement, before anyone relies on the simulated 469 to 24 calls/min.
