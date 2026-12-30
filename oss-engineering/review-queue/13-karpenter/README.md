# Poll long-running instance terminations less often

[Issue 3744](https://github.com/kubernetes-sigs/karpenter/issues/3744) ·
[Research](../../research/dossiers/karpenter-3744.md) ·
[Patch](change.diff) · [Call counts](counts.json) · [Test records](checks.zip)

Reviewed against [9b8f1e89dd5e2505439158b4ba3bc00261c2d554](https://github.com/kubernetes-sigs/karpenter/tree/9b8f1e89dd5e2505439158b4ba3bc00261c2d554).

The [AWS provider discussion](https://github.com/aws/karpenter-provider-aws/issues/10048#issuecomment-8166776687)
also has a volunteer for bounded batching. The change here adjusts the
interval after a successful pending delete. It measures calls to the
provider interface. Provider batching can change the number of API calls
behind those calls.

**Owner decision.** Decide whether the reduction in calls to the provider interface
justifies a longer wait for finalizers. Ask for direction on acceptable delay and
whether a design proposal is needed. This is a core polling experiment. Provider
batching, duplicate lookups and drift checks need separate evidence.

## What changes

After a successful asynchronous `Delete`, the Node and NodeClaim controllers
request the next check in one quarter of the elapsed time since
`InstanceTerminating` became true, clamped to 5–30 seconds. A missing, false,
zero or future transition time gives 5 seconds. This keeps time spent draining
out of the calculation. Restart continuity depends on persisted status. Clock
jumps or old status can advance the schedule. The existing error and NotFound
paths, drain logic, watches and rate limiters stay in place.

## Results

The [repeat run on `1d3c5062`](current/) passed the full Go build, targeted
`go vet` and all three changed packages. One local control plane restarted
during setup. No individual tests needed retries.
The local Kubernetes test server ran 32 termination, 87 lifecycle and 4 NodeClaim
utility specs. The new Go test also passed all 13 interval cases.

[The replay](replay.py) exercises the actual controllers with a fake client,
a deterministic asynchronous provider and a virtual clock. It checks finalizer
behavior, removal, polling bounds, exact provider call and reconcile counts,
and final lag for 20 durations on each of three paths. All 60 paired comparisons passed.
Time starts at the first Delete. Lag runs from modeled provider disappearance
to observed NodeClaim cleanup.

| Path | Duration in seconds | Delete calls before → after | Get calls before → after | Lag in seconds before → after |
|---|---:|---:|---:|---:|
| Ready | 2 | 3 → 3 | 0 → 0 | 3 → 3 |
| Ready | 31.250 | 9 → 8 | 0 → 0 | 3.750 → 0 |
| Ready | 31.251 | 9 → 9 | 0 → 0 | 3.749 → 7.812 |
| Ready | 149.012 | 32 → 16 | 0 → 0 | 0.988 → 30.000 |
| Ready | 302 | 63 → 21 | 0 → 0 | 3 → 27.012 |
| Ready becomes Unknown after 50 seconds | 49 | 12 → 10 | 0 → 1 | 1 → 12.035 |
| Unregistered | 62 | 14 → 11 | 0 → 0 | 3 → 14.294 |

Per path the candidate made fewer Delete calls at 11 durations and tied at 9.
Cleanup was later in 11, earlier in 4 and unchanged in 5. These deliberately
chosen boundary cases have no production frequency weights. In those 60
comparisons the largest added lag was 29.012 seconds. A 30 second requested interval places no bound on
wall-clock queue delay. The Unknown change only occurs at the next reconcile
after 50 seconds. An actual watch could trigger it sooner.

The virtual replay has one claim, no pods or attachments and a manually
scheduled final lifecycle pass. It excludes provider latency, failures,
restarts and queue contention. Counted calls do not establish cloud API
request counts, dollar savings or a 10–50× improvement.

The [timing model](timing.py) checks the saved maximum and illustrates why
a polling cap alone cannot predict cleanup time. Kubernetes timestamps
serialize at whole-second precision. Assume a Ready node disappears
150 seconds after the first Delete. With zero service latency and no
watch events, moving the initial transition from 159 to 160 milliseconds
into a second changes the modeled lag from 29.998 seconds to 0.003.
At 159 milliseconds, a Node update at 150.025 seconds can bring cleanup
forward to 25 milliseconds after disappearance. Without that event, if
workers are unavailable from second 179 to 183, the modeled lag reaches
33 seconds. The update and outage scenarios are modeled.

The [restart replay](restarts/) tested both boundary times on the
selected Karpenter revision. It persisted status as JSON and reconstructed
each controller and client between reconciles. Both controller paths
measured 29.998003400 seconds of lag at 159 ms and 0.002963866 at
160 ms. The baseline lag was zero for both. The ten scenarios per
build also included provider failures and status conflicts.

## Replay

Prepare both checkouts using the [queue instructions](../README.md#replay).
Use Go 1.26.12 and the pinned module dependencies. The comparison needs no
cluster. The controller suites require local envtest binaries. Set
`KUBEBUILDER_ASSETS` to a directory containing `etcd`, `kube-apiserver` and
`kubectl` from [envtest 1.36.2](https://github.com/kubernetes-sigs/controller-tools/releases/tag/envtest-v1.36.2)
for the tested configuration.

```bash
python3 "$CASE/replay.py" "$BASE" "$AFTER" --output "$OUT/counts.json"
cmp "$CASE/counts.json" "$OUT/counts.json"
python3 "$CASE/timing.py" "$OUT/counts.json"
cd "$AFTER"
go build -mod=readonly ./...
pkgs=(./pkg/controllers/node/termination ./pkg/controllers/nodeclaim/lifecycle ./pkg/utils/nodeclaim)
go vet -mod=readonly "${pkgs[@]}"
export USE_EXISTING_CLUSTER=false KUBECONFIG=/dev/null K8S_VERSION=1.36.2
go test -mod=readonly -p 1 -count=1 -timeout 35m -v "${pkgs[@]}"
```

The replay uses [the original Go fixture](../../investigations/karpenter-3744/core-callcount/callcount_test.go)
and [additional assertions](probe_test.go) in a temporary overlay.
The local test run invoked the controller packages together and the utility
package separately. Neither used a live cluster.

## Draft for the owner

Would a bounded increase in the termination check interval be acceptable for
providers with long deletes? In a 302 second simulated termination with a
Ready node, this changed 63 Delete calls to 21 and delayed cleanup by about
24 seconds. I would like to agree on the cleanup budget and which provider
metrics to collect before pursuing this change.

Codex assisted with the implementation, tests and analysis. The project’s
agent guidelines reserve upstream issues, pull requests and comments for
people. The owner should verify and rewrite any public version.
