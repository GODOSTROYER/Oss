# Wave A: CNCF / Kubernetes platform (as of 2026-12-24 UTC)

Labels: **VERIFIED** = fetched or run this session. **INFERRED** = my reasoning. **UNVERIFIED** = not checked.
GitHub pages were read through a summarising fetch tool, so page-derived quotes are as that tool returned them. Raw files (policies, source code) were read directly.
Performance numbers belong to the issue/PR authors unless marked "measured here".
Research was read-only upstream: nothing was posted, opened or pushed.

## 1. Bottom line

- Best sustained target: **kubernetes-sigs/karpenter**. In-tree CPU-only benchmarks, a sampled first-time perf PR merged in 19 days, accepted and unclaimed perf issues. Adjacent second: **kubernetes-sigs/cluster-autoscaler**. **Kueue** is a strong project, but every perf issue I read was claimed, parked or unproven.
- The domain is very crowded. Attractive perf issues often get several PRs within days. Two issues that looked open (k8s #139111, #139526) were already fixed by merged PRs.
- AI rules are the biggest risk: every assigned repo either requires disclosure or restricts agents. See section 3.
- GSoC: none of the assigned repos had its own entry in the CNCF 2025 or 2026 idea lists. The 2027 list is still empty.

## 2. Repository status

Versions come from `proxy.golang.org/<module>/@latest` (VERIFIED). Default branch was confirmed by raw files resolving.

| Repo | Branch | Latest version | Language | Build here | Perf 1-5 | Verdict |
|---|---|---|---|---|---|---|
| kubernetes/kubernetes | master | v1.38.0 (2026-12-16) | Go | moderate | 5 | maybe |
| kubernetes/autoscaler (VPA) | master | pseudo-version only (2026-10-18); HEAD commit 2026-12-23 | Go | easy | 3 | maybe |
| kubernetes-sigs/cluster-autoscaler (adjacent) | main | no releases shown; PRs merged 2026-12-23 | Go | easy | 5 | deep dive |
| kubernetes-sigs/kueue | main | v0.21.2 (2026-12-17) | Go | easy | 5 | maybe |
| kubernetes-sigs/karpenter | main | v1.16.0 (2026-12-24) | Go | easy | 5 | deep dive |
| containerd/containerd | main | v2.4.4 (2026-12-22); 1.7 line v1.7.36 (2026-09-24) | Go | moderate | 3 | maybe |
| cilium/cilium | main | v1.20.6 (2026-12-17) | Go, C/eBPF | hard | 2 | skip |
| envoyproxy/envoy | main | v1.40.2 (2026-10-27) | C++ (Bazel) | hard | 4 | skip |

Build ratings are INFERRED except VPA, which was **built and tested here** (Go 1.27.5): the recommender model package compiled and benchmarked in about 80 s cold.

## 3. Contribution and AI rules (VERIFIED)

### Kubernetes (covers kubernetes/* and kubernetes-sigs/*)
https://github.com/kubernetes/community/blob/main/contributors/guide/contributing.md#ai-guidance
- "Using AI tools to help write your pull request or issue is acceptable, but as the author, you are responsible for understanding and explaining your changes and interacting with reviewers. If you used AI tools in preparing your PR or issue, you must disclose this in the description of your PR or issue."
- "Listing AI tooling as a co-author, co-signing commits using an AI tool, or using the `assisted-by`, `co-developed` or similar commit trailer is not allowed."
- "Large AI generated PRs and AI generated commit messages are not allowed."
- "Do not leave the first review of AI generated changes to the reviewers."
- "if you cannot explain why a change was made, the PR will be closed."
- "When responding to review or issue comments, you must do so without relying solely on AI tools."
- Repeated violations "may result in loss of access".
- Class: **restricts_autonomous**, with mandatory disclosure. CNCF CLA required.
- **Practical consequence:** upstream commits here must carry no AI trailer and must have a human-written message; disclosure goes in the PR description.

Per repo:
- **kubernetes/kubernetes** AGENTS.md: "disclose whether AI was used and briefly describe how". No `@mentions`, `fixes #` or `Co-authored-by:` in commit messages. Commands: `make test WHAT=...`, `make test-integration`, `make verify`. Enhancements go through KEPs.
- **kubernetes/autoscaler**: no AGENTS.md; the Kubernetes policy applies. On PR https://github.com/kubernetes/autoscaler/pull/10101 (2026-08-03) VPA maintainer adrianmoisey said maintainers were unlikely to review AI-assisted PRs because of an AI backlog. He is not against AI use, but against wholly AI-generated PRs, and wants human-reasoned, hand-tested work (paraphrase).
- **cluster-autoscaler**: CLA plus Kubernetes guide; no AGENTS.md (404). OWNERS approvers: sig-autoscaling-leads, aleksandra-malinowska, BigDarkClown, Choraden, mtrqq, norbertcyran, towca, x13n. Reviewers: aleksandra-malinowska, BigDarkClown, Choraden, damikag, x13n.
- **kueue** AGENTS.md: follows the Kubernetes policy; disclose in PRs, issues and comments; no AI authorship markers; search open and closed PRs before implementing. `make verify`.
- **karpenter** AGENTS.md (for agents): "Never create an issue. Never create a PR. Never create or reply to comments." Humans must submit. CONTRIBUTING: CLA, conventional commits (`perf:` prefix), self-assignment is "not authoritative", RFC and feature-lifecycle process, split large changes.

### containerd
- CONTRIBUTING: "Pull requests must be opened by a human. Any use of automation to create pull requests must be approved by a maintainer." and "All AI-generated or AI-assisted submissions... must be reviewed by the human author before being submitted."
- https://github.com/containerd/project/blob/main/CONTRIBUTING.md#coding-agent-usage lists as unacceptable: "Using AI to generate replies to review comments or issue discussions", unverified AI code, and not running tests locally.
- On #14792 maintainer samuelkarp wrote "Please don't have your LLM pretend to be a maintainer."
- DCO sign-off. Class: **restricts_autonomous**.

### Cilium
https://github.com/cilium/community/blob/main/AI-POLICY.md
- "Brainstorm ideas for implementation cases, but write the actual code yourself"
- "Report the use of Generative AI tools for non-trivial preparation of submissions (that is, at level 2 or higher on the [AI Influence Level])"
- Not acceptable to "Communicate in any Cilium community space with content that is substantially written using Generative AI tools". Undisclosed use may lead to closure.
- DCO. Class: **restricts_autonomous**, the strictest here.

### Envoy
CONTRIBUTING, "Use of generative AI policy": allowed "as long as the submitter fully understands the code being submitted"; "You are transparent about your AI usage... please include that information in the PR description"; not allowed: "PRs which the submitter does not understand or take full ownership of."
Human DCO sign-off; an issue first for changes over 100 LOC or user-facing changes; 100% coverage for new code. Class: **disclosure_required**, with ownership conditions.

### Kubernetes contributor ladder
https://github.com/kubernetes/community/blob/master/community-membership.md
- **Member:** multiple contributions including at least one merged PR, sponsored by 2 reviewers from multiple member companies, 2FA, request in kubernetes/org.
- **Reviewer (OWNERS):** member at least 3 months, primary reviewer on at least 5 PRs, reviewed or merged at least 20 substantial PRs, sponsored by a subproject approver.
- **Approver:** experienced, active reviewer; OWNERS approver entry. Detailed requirements not read.
- **Subproject owner:** listed in sigs.yaml.

## 4. GSoC (VERIFIED)

https://github.com/cncf/mentoring/tree/main/programs/summerofcode
- **2027.md:** template only, no ideas. Organisation applications Jan 18 - Feb 2, 2027. CNCF recommends project proposals by **Jan 13, 2027**.
- **2026.md headings:** Drasi, Inspektor Gadget, Jaeger, kgateway, KitOps, Kmesh, kpt, ModelPack, OpenKruise, OSCAL Compass, PipeCD, WasmEdge.
- **2025.md headings:** etcd, Harbor, Jaeger, KCL, Knative Functions, Konveyor, KubeArmor, Kubebuilder, KubeStellar, Kubewarden, Lima, LitmusChaos, Meshery, Open Cluster Management, ORAS, TUF, Vitess, WasmEdge. Kueue, Karpenter, containerd, Cilium, Envoy and cluster autoscaler do not appear.
- **2024.md** included a Kubernetes Gateway API (ingress2gateway) idea.
- CNCF as a 2026 mentoring org: https://www.cncf.io/blog/2026/02/26/cncf-joins-2026-google-summer-of-code-as-mentoring-organization-calling-all-contributors/
- These are idea-list entries, not proof of accepted projects. Other programmes and other umbrella orgs were not checked.
- INFERRED: Kubernetes subprojects do take part sometimes (Kubebuilder and etcd in 2025), so a Karpenter/CA/Kueue idea is possible only if a maintainer volunteers. Do not plan on it.

## 5. Community signals (small samples, not statistics)

- **karpenter** (about 8 external perf PRs looked at): #3310 by a first-time contributor, opened Sep 9, merged Sep 28, 2026 (19 days, DerekFrank). #2990 merged May 13. Against that, bpineau's #3711, #3712, #3747 and #3749 are open since Nov 30 or later with no visible approval, and #2998 (benchmarks) is open since May. #3510 has a contributor approval but still lacks an OWNERS approval.
- **autoscaler/VPA** (2 external, plus maintainer PRs): #10704 opened Nov 21, first review Nov 22, benchmark requested, merged Dec 10, 2026. #10101 (AI-assisted) went rotten and was closed Dec 21.
- **cluster-autoscaler** (6): wikoion's benchmark #137 merged Nov 25. iksaif's #282, #283, #284 open; #285 closed as a duplicate of merged #248; #286 on hold.
- **kueue** (first 15 merged PRs with `ok-to-test`): all merged Dec 21-24, 2026, by about 12 different authors, mostly docs, tests and flake fixes. External throughput is high, but perf merges come mostly from thc1006, kshalot and apullo777.
- **kubernetes** sig/scheduling: many external perf PRs sit at needs-ok-to-test/needs-triage. The first 25 of 796 merged perf results are mostly known contributors. #139142 took May 18 to Jul 3, 2026.
- **containerd** (25 recently updated merged PRs): mostly mxpv, samuelkarp, kzys, mikebrow; a few from others (lejeprince, thc1006, filip7575, ningmingxiao, chrishenzie). Affiliations not checked.
- **cilium, envoy:** external PRs NOT sampled.

## 6. Opportunities (best first)

### 6.1 karpenter #3744 (core half): fixed 5 s delete polling
https://github.com/kubernetes-sigs/karpenter/issues/3744
- **State:** open since Dec 11, 2026; `triage/accepted`, `needs-priority`; no assignee, no linked PR. Opened and triaged by AndrewSirenko, an active contributor; page evidence suggests he is not an OWNERS approver (his approval on #3510 did not count).
- **Problem:** the NodeClaim lifecycle and node termination controllers call the cloud provider every 5 s for each terminating NodeClaim. The author estimates 60-120 DescribeInstances/min at 1,000 nodes with 100 nodes/min scale-in.
- **Code (VERIFIED on main):** `RequeueAfter: 5 * time.Second` in `pkg/controllers/node/termination/controller.go` (about L288-294) and `pkg/controllers/nodeclaim/lifecycle/controller.go` (about L233-254).
- **Proposed in the issue:** backoff such as 5 s growing to 30 s, or one shared poll.
- **Competing work:** none found on the first page (25 of 34) of a termination/requeue PR search. Adjacent: #3610 (retry settings), #3577 (RequeueAfter handling), #3256 (termination contract RFC).
- **Verify here:** yes. Fake cloud provider and fake clock; count Get/Delete calls and added detection delay.
- **Risks:** slower termination detection can hold capacity and finalizers longer; maintainers may prefer the shared poll; the issue author may do it. Ask which design first.
- **Effort (INFERRED):** 2-4 days.

### 6.2 VPA #5687: recommender memory with Prometheus history
https://github.com/kubernetes/autoscaler/issues/5687
- **State:** open since Apr 16, 2023; `help wanted`, kind/bug; no assignee. adrianmoisey, Oct 16, 2025: "Contributions are welcome!" m-messiah (Jul 2025) reported about 5 GiB on 1.4.1 and that memory-saver does not pre-filter.
- **Code (VERIFIED at e74ca6b38):** `InitFromHistoryProvider` (`vertical-pod-autoscaler/pkg/recommender/input/cluster_feeder.go` L231) adds every historical pod, container and sample with no `memorySaveMode` check. `LoadPods` (L458) does check.
- **Not a one-line fix:** `InitFromCheckpoints` calls `LoadVPAs` first; the history path does not, and `initHistoryProvider` runs before the first `RunOnce`. The VPA list is therefore empty at that point, so a naive `matchesVPA` filter would drop everything.
- **Measured here** (throwaway test in a scratch copy, synthetic: 1 container, 400 samples and unique labels per pod, `memorySaveMode: true`, no VPAs):

  | Pods in history | State retained | Per pod |
  |---|---|---|
  | 1,000 | 3.9 MiB | 3.9 KiB |
  | 10,000 | 38.1 MiB | 3.9 KiB |
  | 20,000 | 76.2 MiB | 3.9 KiB |

  This confirms unmatched pods are kept. It also suggests this filter alone does **not** explain 5 GiB: that would need over a million pods at this rate.
- INFERRED: the decoded history is probably larger. `GetClusterHistory` holds all samples for all pods; at 48 bytes each, 400 samples is about 19 KiB per pod, before Prometheus's own matrix. Filtering while reading, or querying per namespace, may matter more. Profile before proposing.
- **Already fixed:** the labelSetMap leak from the issue (`garbageCollectLabelSetMaps`).
- **Competing work:** #10101 closed unmerged. **#10684** (open, unreviewed, needs-ok-to-test) changes the same function and already moves `LoadVPAs` before history. Coordinate with it or wait for it.
- **Maintainer mood:** adrianmoisey closed umbrella #10777 on Dec 8, 2026, saying VPA "isn't ready for this type of change" and that performance is not a significant user problem. A small fix to a user-reported bug is different, but this is a real headwind.
- **Verify here:** yes. **Effort (INFERRED):** 3-5 days including heap profiles.

### 6.3 cluster-autoscaler #314 follow-up: InterPodAffinity PreFilter cost
https://github.com/kubernetes-sigs/cluster-autoscaler/issues/314
- **State:** open since Nov 30, 2026; `triage/accepted` by approver norbertcyran (Dec 1), who called it "very promising"; no assignee.
- **Problem:** at 2.5k nodes, 20k pods and 220 node groups, RunOnce takes about 1 s median and 5-6 s p99. InterPodAffinity PreFilter was 40% of CA CPU in the author's profiles.
- **Claimed:** #282, #283, #284 (open, iksaif); #286 benchmarks (on hold, `cncf-cla: no` when read). #285 was closed as a duplicate of merged #248.
- **Unclaimed:** (a) evaluating the alpha gate `InterPodAffinityHostnameFastPath`, suggested by norbertcyran, on the merged #137 benchmark; (b) caching PreFilter state across node groups, which the author left out "for now".
- **Start with (a):** a measurement posted by the human contributor is useful whatever happens to the PRs. (b) is harder because the template node adds a topology domain.
- **Overlaps:** #30 (affinity cache, wikoion), #102 (timeout), #321 series (#322-#326, johnbelamaric drafts).
- **Verify here:** yes for benchmarks; the 2.5k-node scale was not tried. **Effort (INFERRED):** 2-3 days for (a); 2+ weeks for (b).

### 6.4 kubernetes #145315: DRA PreFilter per-pod O(N) work
https://github.com/kubernetes/kubernetes/issues/145315
- **State:** open since Dec 23, 2026 (ngcxy); needs-triage; no assignee or human comments. A PR search for the number returned 0 results.
- **Code (VERIFIED on master):** `allocatedDevices.get()` clones the ID set under RLock; `NewAllocator` (`allocator_incubating.go`) rebuilds `slicesOnNode` on each call; `ListPatchedResourceSlices` rebuilds its list on each call.
- **Precedent:** pohly's #142406 (merged Oct 28) shows allocator perf work backed by scheduler_perf is accepted.
- **Competing:** 17 open DRA PRs checked by title; none is about cross-cycle caching.
- **Risks:** one day old and untriaged; the author may implement it; subtle invalidation. Wait for triage and ask before coding.
- **Verify here:** partially (unit benchmarks yes; large scheduler_perf runs uncertain on 4 vCPU). **Effort (INFERRED):** 1-2 weeks.

### 6.5 karpenter #3319 part 2: opt-out for expensive per-object metrics
https://github.com/kubernetes-sigs/karpenter/issues/3319
- **State:** open; `triage/accepted`; no assignee. Part 1 is ryan-mist's open #3510 (author reports 15-24% lower controller CPU in KWOK at about 965 nodes and 10k pods). That page shows no opt-out in its scope.
- **Signal:** ryan-mist proposed an audit follow-up (Oct 28); DerekFrank said the flag needs a revisit.
- **Risks:** the design is not agreed; #3412 also touches metrics labels; ryan-mist may continue. Offer the audit rather than a flag PR.
- **Verify here:** yes (KWOK, benchmarks). **Effort (INFERRED):** 3-5 days after agreement.

### 6.6 containerd #13967: snapshot usage walk burns CPU
https://github.com/containerd/containerd/issues/13967
- **State:** open; kind/performance; no assignee or linked PR.
- **Problem:** the CRI snapshot syncer re-walks active snapshots each period. danya02 (Dec 16) reported about 60% of a core at the default 10 s and about 1% at 3600 s on overlayfs.
- **Code (VERIFIED):** `internal/cri/server/images/snapshots.go` `sync()`, with "TODO(random-liu): This is expensive."
- **Signal:** on the earlier #6067, estesp (Feb 8, 2022) said "a configuration knob to turn off the 'syncer'" would be a more complete solution. No reply from other maintainers; a bot closed it as stale in Nov 2024. No maintainer signal on #13967.
- **Competing:** #13072 disables a *different* collector (statsCollector). Reporter cono has a btrfs squota patch and offers to clean it up, so leave btrfs alone.
- **Risks:** kubelet eviction uses these stats; a large interval is an existing workaround. Discuss first.
- **Verify here:** partially (overlayfs, synthetic file trees). **Effort (INFERRED):** 3-5 days.

## 7. Rejected or claimed

**Kueue**
- #14608: assigned to hahahaheihei Aug 19, stale Dec 20; mimowo wants it. A polite handover question is possible.
- #21494/#21623 (zhengchenyu: #21503, #21625, #21626); #20403 (thc1006); #13541 (kshalot, new volunteer Dec 14); #17583 (parked, #17584); #14386 (ShitK); #18521 (gola, #18522); #14231 (#14775).
- #14157: records a known tradeoff; the body says nothing is planned; rotten.
- #13695: umbrella, only bot comments since Jul 31, rotten.
- #16629: controller memory growth under JobSet requeue. Unassigned, but A-RYAN-1 has been working on reproduction since Oct 18 and could not reproduce on v0.20.2. Cause unconfirmed.

**Karpenter:** #3751 (bpineau, #3784; part needs an RFC), #2972 (assigned GaneshBannur), #3300 (maheshrijal, #3572), #2997 (#2998, #3299).

**Kubernetes**
- #144144 (VolumeBinding capacity scan; code confirmed, but #144483, #144514, #144143, #144870 are open).
- #139111 (fixed by merged #139142), #139526 (fixed by merged #139928).
- #139250 (watch cache shrink; #141587 and #141195 open), #137654 (#142335), #144051 (#144052, #143804), #145192 (pexlor), #144279 (#144299), #140709 (#140753), #145006 (#145005).
- #144589/#144601 (johnbelamaric): he said on Dec 23 others may pick up items in #144589. `PodUsageFunc` was asked for by Cindia-blue Dec 17. serathius and Jefftree object to KWOK-only evidence.
- #142223, #137109: maintainer-led.

**Autoscaler:** CA #289 (shaikenov, #292), #10550 (someone looking since Nov 19), #9530 (x13n, #9531).

**VPA matching:** the admission controller (#10138) and updater (#10413) already use an index. The recommender's `matchesVPA`, `addPodToItsVpa` and `GetMatchingPods` still scan linearly (VERIFIED in code). No open PR found in a 7-result search. Given the #10777 closure, treat as a question to ask, not a PR to send.

**containerd:** #14792 (author has a prototype), #13558 (needs weeks of uptime), #13559 (gzip decode; PR #13560 exists), #14773 (not read).

**cilium:** 19 open `kind/performance`, mostly eBPF datapath, IPsec, WireGuard. **envoy:** 48 open `area/perf` (first 20 seen); #32055 and #32054 (streaming admin endpoints) are help wanted, but not investigated.

## 8. Uncertainties and access limits

- The GitHub API was unavailable; issue sidebars often omit PRs that exist, so searches were used. Some searches were read only on page 1.
- Not done: cilium/envoy external-PR sampling, building anything except VPA, any before/after optimisation measurement.
- About 105 fetches and commands were used, over the suggested 35-70.
- Local artefacts: sparse clone at `/home/user/upstream/kubernetes__autoscaler` (unmodified); the measurement test is in a scratch copy only.

## 9. Suggested order

1. Read karpenter's termination controllers, then have the human contributor ask on #3744 which design is wanted.
2. While waiting, measure `InterPodAffinityHostnameFastPath` for cluster-autoscaler #314.
3. Profile VPA #5687 only after checking where #10684 stands.
4. Write every upstream comment, commit message and PR description personally, and disclose AI use.
