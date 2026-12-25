# Dossier: karpenter-3744 - termination polling of the cloud provider every 5 s

Last checked: 2026-12-24 23:59 UTC (issue, PR searches, `git ls-remote`). Written 2026-12-25.
Labels: VERIFIED (fetched this session), MEASURED (run this session), INFERRED, HYPOTHESIS, UNVERIFIED.
GitHub pages were read through a summarizing fetcher, so quotes from issues and PRs are as that tool returned them. Quotes from repository files come from raw files.

## 0. Bottom line

- Open, accepted, unassigned, no PR. The author, AndrewSirenko, became a karpenter maintainer on Dec 18 (#3741). The first-wave note that he is not an approver is out of date. VERIFIED.
- **The core fix the issue proposes barely helps the provider it was written for.** Backoff cuts core `Delete` calls by 21-54% at a 60 s termination time, but AWS `DescribeInstances` calls by only 4-6%, because the AWS provider already batches polls that land close together. MEASURED in simulation.
- Backoff does help providers that make one GET per poll, such as GCP and Linode, in direct proportion.
- **The largest cost at 100 nodes/min is not mentioned in the issue.** Each NotFound answer on AWS triggers one extra unbatched `DescribeInstances`, and core asks twice per node after the instance is gone. That is 200 of about 470 calls/min in the simulation. The first half is a bug-sized fix in **aws/karpenter-provider-aws**, not here.
- Backoff has a real price: nodes stay as dead Node objects longer (mean 2.7 s becomes 8-15 s, worst case 30 s). Users already complain about that in #2468.
- Verdict: a good, small, honest discussion opener with data no one else has. As a headline performance contribution it is weak. The human should post the finding and ask before writing code.

## 1. Status today

| Item | Finding | Label |
|---|---|---|
| Issue | https://github.com/kubernetes-sigs/karpenter/issues/3744 "Decrease Provider API usage by 10-50x", open since Dec 11, 2026 | VERIFIED |
| Labels | `triage/accepted`, `needs-priority`. No `help wanted`, no `needs-design` | VERIFIED |
| Assignee, linked PRs | None. Development shows no branches or PRs | VERIFIED |
| Comments | One: AndrewSirenko, Dec 15, "/triage accepted" | VERIFIED |
| Willingness to contribute | No one has offered. The body has only the generic "assign yourself" guidance | VERIFIED |
| Origin | Body says it was drafted by an AI coding agent under the maintainer's direction | VERIFIED |
| Provider twin | https://github.com/aws/karpenter-provider-aws/issues/10048, open, no assignee, no comments | VERIFIED |
| Default branch | `main` = 108290a0e80fe011a473814b9b8c67acae5d023e, unchanged at 23:59 UTC | VERIFIED |

**"Backlog" caution.** The page shows a project column "Backlog". FEATURE_LIFECYCLE.md says issues with the `backlog` *label* are not open: "An RFC/PR will likely not get reviewed if submitted." #3744 does not carry that label, and the same column appears on #3769, another issue by the same author. INFERRED: the column is a board default. Worth confirming in the first comment.

PR searches (VERIFIED, web listing):
- `3744`: 0 results. `is:open polling`: 0 open (26 closed not listed).
- `requeue termination`: 22, all merged, none changes the interval.
- `cloudprovider delete API calls`: 9, one open (#3706, unrelated).
- `is:open backoff`: 9, only #3610 is adjacent.
- `NodeClaim finalize OR InstanceTerminating`, open: 7, only #3256 is adjacent.
- Newest 25 of 210 open PRs: none on point (judged by title).
- Author AndrewSirenko, newest 25 of 54: none. Author komer3: #3610 and one docs PR.
- AWS repo, `DescribeInstances` newest 25 of 51 and open `terminat` (3): none touches the terminating-poll window or the per-ID fallback.
- File history on `main`: the 5 s constant came in with #1195 (Jun 2024) and moved with #1721 (Sep 2024). No later change.

Not searched: branches on forks, Slack, working group notes.

## 2. Adjacent and competing work

| Item | Why it matters |
|---|---|
| #3610 (komer3, open since Nov 13; reviewed by contributor ketanjani21; needs an approver) | Lets providers set *error* retry delays for the same two controllers. It does not appear to touch the 5 s success requeue (INFERRED from its description; I did not read its diff). A maintainer may want the poll interval added to the same `WithRetryConfig` seam |
| #3554, #3555 (komer3) | AndrewSirenko wants "a bunch of seams" for knobs providers are best placed to tune. This is the best evidence of maintainer design taste |
| #3256 (ketanjani21, RFC, open since Aug 22) | Formalizes the termination contract, including idempotent instance termination. I read its description, not the RFC file |
| #3577 (AndrewSirenko, open) | Lint rule for non-positive `RequeueAfter`. Any computed delay must keep a positive floor |
| aws #10040 (merged Dec 15), #10044 (draft) | The maintainer is working through his own list. Items 1 and 2 are done or in progress; item 3 is the terminating poll |
| aws #10043 (draft) | EC2 calls-per-action gates. The natural benchmark |

Risk: he may do item 3 himself. INFERRED.

## 3. Policy

**karpenter AGENTS.md** (https://raw.githubusercontent.com/kubernetes-sigs/karpenter/main/AGENTS.md; CLAUDE.md has the same content), section "Issue and PR Guidelines":
> - Never create an issue.
> - Never create a PR.
> - Never create or reply to comments.

These are instructions to coding agents. They do not forbid AI-assisted code. The PR template has an "AI Disclosure" section:
> - [ ] I used AI assistance to help produce this contribution.
> - [ ] I have verified the AI generated code prior to submission.
> - [ ] I will engage with review comments directly and will not use AI to write my replies.

**Kubernetes AI guidance** (https://raw.githubusercontent.com/kubernetes/community/main/contributors/guide/contributing.md#ai-guidance):
> If you used AI tools in preparing your PR or issue, you must disclose this in the description of your PR or issue.

> Listing AI tooling as a co-author, co-signing commits using an AI tool, or using the `assisted-by`, `co-developed` or similar commit trailer is not allowed.

> [Large AI generated] PRs and AI generated commit messages are not allowed.

> When responding to review or issue comments, you must do so without relying solely on AI tools.

> if you cannot explain why a change was made, the PR will be closed.

Policy class: **restricts_autonomous**, with mandatory disclosure. Not an exclusion.

**Local tooling conflict.** This environment's default commit attribution adds a `Co-Authored-By: Claude` trailer. That is forbidden upstream. Any upstream commit must be made by the human, with a human-written message and no such trailer.

**Claiming** (CONTRIBUTING.md): "If you want to work on an issue, assign yourself to indicate that you're working on it. Assigning is not authoritative". Non-feature work: "open a pull request referencing the relevant issue". An RFC is likely needed for "changing cloud provider interface signatures" or "Introducing new controllers" (FEATURE_LIFECYCLE.md). So option A needs no RFC; option C does.

**First public step (the human, in their own words):** comment on #3744 with the table from section 5 and one question: is a small core backoff still wanted given that it saves AWS little, or should the poll interval be a provider seam next to #3610? Then `/assign` only if the answer is yes.

An AI assistant may investigate, run tests, prototype and review. It may not post, open the PR, write the commit message, or write review replies.

## 4. Root cause (at 108290a0e8)

VERIFIED by reading the code:
- `pkg/controllers/node/termination/controller.go:288-294`: `awaitInstanceTermination` calls `cloudProvider.Delete`, then returns `RequeueAfter: 5 * time.Second` until the provider says NotFound.
- `pkg/controllers/nodeclaim/lifecycle/controller.go:233-254`: the same loop, for NodeClaims that have no Node left.
- Same node file, line 121: once the Node is not Ready, each pass also calls `cloudProvider.Get` first.
- For registered nodes the two controllers do **not** poll at the same time. The lifecycle controller waits while a Node exists. After the Node goes, it calls `Delete` once more.
- A growing delay cannot come from the controller's rate limiter: that limiter grows only on errors, and a successful `RequeueAfter` resets it. The delay has to be computed.

AWS side, module `v1.16.1-0.20261224210513-61aa61e32dae`:
- `pkg/providers/instance/instance.go:301`: `Delete` always describes with `SkipCache`.
- `pkg/batcher/describeinstances.go:41`: the batch closes after 100 ms idle (1 s maximum), so polls 5 s apart in phase do not merge.
- `instance.go:72,232`: the describe filters out `terminated`. A terminated instance is therefore missing from the answer.
- `describeinstances.go:108`: each missing ID is described again on its own. The code comment calls this "rare", but it happens for **every** normally terminated node, once per NotFound check.

Confidence: high for the polling, high for the mechanism of the extra calls, medium for their size in production.
What would falsify it: CloudTrail or `aws_sdk_go_request_total` during a real scale-in showing far fewer than about 2 single-ID describes per removed node; or `karpenter_cloudprovider_duration_seconds_count{method="Delete"}` not growing by about T/5 per node.

One live data point agrees in direction: aws #10043 reports 2.65-2.75 `DescribeInstances` per node removed in three KWOK runs. HYPOTHESIS that the extra calls explain most of it; I did not test that.

## 5. Reproduction

Scripts, logs and exact commands: `/home/user/Oss/oss-engineering/investigations/karpenter-3744/README.md`.
Go 1.27.5. All counts use virtual time and fixed seeds, so shared-machine load does not affect them. No wall-clock timing is claimed.

### 5.1 Real core reconcilers, one node, no envtest (MEASURED)

Instance disappears T after the first `Delete`. Prototype = `clamp(elapsed/4, 5 s, 30 s)`.

| T | Path | Delete, main | Delete, prototype | Extra wait, main | Extra wait, prototype |
|---|---|---|---|---|---|
| 32 s | registered | 9 | 9 | 3 s | 7 s |
| 62 s | registered | 15 | 12 | 3 s | 14 s |
| 122 s | registered | 27 | 15 | 3 s | 27 s |
| 302 s | registered | 63 | 21 | 3 s | 27 s |
| 602 s | registered | 123 | 31 | 3 s | 27 s |

- Every registered case with a Ready node made **two** Delete calls that returned NotFound.
- With the node NotReady after 50 s, `Get` is called as well: 51 times at T = 302 s. On AWS that `Get` can be served from cache. On other providers it may be a real call.

### 5.2 Real AWS provider and batcher, simulated EC2 (MEASURED, simulation)

100 nodes/min removed over 10 min, T = 60 s +-25%, random arrivals. DI = `DescribeInstances`.

| Policy | Delete per node | DI batched/min | DI single-ID/min | DI total/min | Mean lag | p95 lag |
|---|---|---|---|---|---|---|
| fixed 5 s (main) | 13.8 | 269 | 200 | 469 | 2.7 s | 5.1 s |
| 5, 10, 20, 30 s | 6.3 | 253 | 200 | 453 | 14.7 s | 28.7 s |
| elapsed/4 in [5, 30] s | 10.9 | 240 | 200 | 440 | 7.8 s | 15.7 s |
| polls aligned to a 5 s tick | 14.9 | 104 | 200 | 304 | 2.6 s | 4.8 s |
| provider side: 1 s idle, 5 s max window, no per-ID retry | 10.8 | - | - | 24 | 3.9 s | 7.9 s |

- At T = 300 s: main 59.2 Delete per node and 530 DI/min; count backoff 14.2 and 541.
- At 10 nodes/min: main 129 DI/min; count backoff 78; aligned 49. **Backoff helps AWS more when few nodes are terminating**, because less batching happens.
- At 500 nodes/min the single-ID calls are 1,000 of 1,242.
- Dropping core's second Delete alone: 469 to 361 DI/min, with no added lag.
- Three seeds and bursts of 10 or 50 nodes keep the same order. Main ranges 437-476, count backoff 394-448, elapsed/4 406-438, aligned 275-306, provider side 21-25 (`out-sensitivity.log`).

Limits: arrivals, 100 ms API latency, 20 ms between the two final Deletes, and termination times are my assumptions. Totals include the tail after the window. EC2's filter behaviour is as I understand the API, not checked against a live account. My 469/min is above the issue's 60-120/min; the issue says its number came from code and fake-EC2 counts, not a live 1,000-node run. Do not present mine as production figures.

### 5.3 How long do terminations take?

No distribution found. In aws #7019 (closed) users report 51 s, about 5.5 minutes, 5+ minutes on g4dn, and rare cases of hours. VERIFIED that these were reported.

### 5.4 Existing tests

With envtest 1.36.0, both suites pass on `main` and with the prototype overlaid (`node/termination`, `nodeclaim/lifecycle`). MEASURED. The existing `RequeueAfter` assertions of exactly 5 s look only at the first poll, so they would not catch a wrong backoff.

## 6. User impact

- Affected: any cluster scaling in, on a provider whose `Delete` returns before the instance is gone. AWS, GCP and Linode code does this (VERIFIED on their `main`).
- GCP and Linode issue one unbatched GET per poll (VERIFIED). Azure returns early while its own delete is in flight, so it gains little (VERIFIED by reading `deleteImpl`).
- Harm is API quota pressure during large scale-ins. I found no user report blaming the 5 s delete poll itself. #3554 is a Linode report about delete *error* retries.

## 7. Design options

**What maintainers prefer:** not decided. The issue offers "A requeue backoff, for example 5 s growing to 30 s," or one shared poll, with no ranking. The AWS twin says a core backoff would help every provider. No discussion followed.

| Option | Benefit | Risk |
|---|---|---|
| **A. Minimal:** stateless backoff in both controllers, computed from the `InstanceTerminating` transition time | Fewer provider calls for every provider; no new state, no API change; survives restarts | Slower cleanup. Little gain on AWS |
| A2. Align polls to a shared 5 s tick | Best core-only result on AWS (-35%), no added lag | Makes traffic spiky for providers that do not batch. Likely needs to be opt-in |
| **B. Broader:** poll interval as a provider setting beside #3610, and avoid the second Delete | Fits the "seams" direction. -23% on AWS from the second Delete | The second Delete is a leak guard. Skipping it safely needs a durable "instance gone" signal, which may need an RFC |
| **C. Architectural:** one shared poller, for example through `CloudProvider.List` | One poll per tick | New controller, so an RFC. `List` cost grows with cluster size (1,000 per page on AWS), and a missing entry in an eventually consistent list must not count as "gone" |
| **Provider fix (other repo):** keep terminated IDs from being described again, and use a longer window for terminating polls | Largest: 469 to about 24/min in the model | The retry exists for eventual consistency and zonal faults. Must not turn a transient miss into "terminated" |

**Recommendation:** post the data first. If a core change is still wanted, do A with the elapsed-based form, because it bounds the added wait to about a quarter of the time already spent. Offer the AWS single-ID finding on aws #10048 as separate work.

Workloads that could regress under A: disruption flows that wait for the old node to go, reserved-capacity reuse (AWS marks a reservation slot free only on NotFound), and monitoring that counts unreachable nodes (#2468).

Checked and **not** affected (VERIFIED in code): disruption budgets skip nodes whose `InstanceTerminating` is true (`disruption/helpers.go:443`), and NodePool limits ignore nodes marked for deletion (`state/cluster.go:881-885`).

## 8. Benchmark strategy

1. Unit level: count `Delete` calls against a fake clock for several values of T, as in 5.1. This is the main evidence.
2. In production terms: `karpenter_cloudprovider_duration_seconds_count{method="Delete"}` per terminated NodeClaim, and `karpenter_nodeclaims_instance_termination_duration_seconds` for the lag.
3. The core KWOK provider **cannot** show this: its `Delete` returns NotFound at once (`kwok/cloudprovider/cloudprovider.go:165`), so it never polls. perfv2 in core needs an artificial delay first.
4. AWS perfv2 `apiusage` (aws #10043, draft) reports calls per node removed. The published runs used an EKS cluster; we have none.

A maintainer would expect calls per terminated node before and after, plus the added termination latency. Report both or the change looks one-sided.

## 9. Correctness

Invariants to keep:
- The finalizer is removed only after the provider returns NotFound, never because time passed.
- Any other error keeps the existing error backoff.
- The delay is always positive and capped. A zero delay silently drops the requeue.
- The first re-poll stays at 5 s, so quick terminations do not get slower.
- A missing or future transition time falls back to 5 s.
- Node events still trigger an immediate check.

Existing tests: `node/termination/suite_test.go`, `nodeclaim/lifecycle/termination_test.go` (first-poll 5 s assertions at lines 108, 191, 207, 229, 259, 292).
Tests needed: growth and cap over time in both controllers; restart in the middle of a termination; clock skew; NotFound right after a long delay; termination duration metric unchanged in meaning.

## 10. People and process

- OWNERS approvers: karpenter-maintainers (ellistarn, emilie358, DerekFrank, engedaam, jigisha620, ryan-mist, AndrewSirenko) and sig-autoscaling-leads. Reviewer: tallaxes. VERIFIED.
- Most commits in the last year to the two packages: Derek Frank 10, Ryan Mistretta 4. Likely reviewers: DerekFrank, ryan-mist, AndrewSirenko. INFERRED.
- CNCF CLA required. No DCO rule seen. PR template needs a conventional title, linked issue, release note, test description and AI disclosure.

Sample: six PRs by contributors outside the maintainer list (not random; two chosen for being perf work). VERIFIED through the fetcher.

| PR | Opened | First maintainer response | Outcome |
|---|---|---|---|
| #3693 fix, first-timer | Nov 25 | Dec 3 at the latest (another contributor replied the same day) | Merged Dec 3 |
| #3609 fix | Nov 13 | Nov 20 | Merged Nov 20 |
| #3622 feat | Nov 16 | Nov 17 | Merged Dec 12 |
| #3402 fix, first-timer | Oct 9 | Assigned Oct 22, reviewed Nov 19 | Merged Dec 18 |
| #3310 perf, first-timer | Sep 9 | Sep 28 | Merged Sep 28 |
| #3673 perf | Nov 23 | Dec 1 | Open, staleness concern unresolved |

Maintainer response took 1 to 41 days. More than ten perf PRs from outside contributors are open, so expect a queue. 210 PRs are open in total.

## 11. Effort, hardware, GSoC

- Human effort (INFERRED): 1 day to learn the two controllers and re-run the counts; 1-2 days for A with tests; 1-2 days of review. Total 3-5 days. B adds a week or more. C is weeks plus an RFC.
- Hardware: none special. A live AWS check would need an account and money.
- GSoC: Karpenter does not appear in the CNCF GSoC idea files for 2024, 2025 or 2026 (0 matches each). The 2027 file exists and its Ideas section is still empty. CNCF asks for proposals by Jan 13, 2027, and each needs two mentors. No live Karpenter thread found. VERIFIED.

## 12. Why it might be rejected

1. "Backoff saves AWS 4-6% and makes nodes linger up to 30 s." Our own data makes this argument.
2. The maintainer decides the fix belongs in the provider batcher, or does it himself.
3. He asks for a provider-tunable setting and folds it into #3610.
4. Slower Node removal conflicts with #2468, which was triaged as accepted and later lost that label as stale.
5. No measurement from a real cluster.
6. `needs-priority`: it may simply wait.

## 13. Proposed score

| Criterion | Score | Reason |
|---|---|---|
| Production impact | 8/18 | Default path, but matters mainly for large scale-ins |
| Measured benefit | 5/15 | -21 to -54% provider `Delete` calls at T = 60 s; only -4 to -6% EC2 calls |
| Technical depth | 5/12 | Small core change; the analysis is deeper than the patch |
| Demand and alignment | 7/12 | Maintainer wrote and accepted it, but no design is agreed |
| Reproducibility | 9/10 | Deterministic, no cluster needed |
| Feasibility | 9/10 | |
| Ownership potential | 5/8 | Termination area plus call-count tests |
| GSoC | 1/7 | No verified route |
| Portfolio | 3/5 | |
| Reviewability | 3/3 | |
| **Subtotal** | **55** | |
| Design not agreed | -3 | |
| Behaviour risk: slower finalizer removal | -2 | |
| Overlap with #3610 and the maintainer's own provider work | -3 | |
| **Total** | **47** | |

Confidence: high on status, policy and core counts; medium on AWS figures (simulated); low on which design is wanted.

## 14. Field summary

- **Repository / issue:** kubernetes-sigs/karpenter, https://github.com/kubernetes-sigs/karpenter/issues/3744
- **Relevant files:** the two controllers in section 4; `pkg/cloudprovider/types.go`; tests in section 9
- **Existing implementation:** fixed 5 s requeue in two places, error backoff only on errors
- **Proposed investigation:** done here. Remaining: a live count on a real AWS cluster, and reading #3256 and #3610 in full
- **Possible implementation:** option A after maintainer agreement
- **Competing work:** none direct; #3610 and aws #10043/#10044 adjacent
- **AI policy:** restricts_autonomous, disclosure required, no AI trailers, no AI commit messages
- **Required hardware:** none
