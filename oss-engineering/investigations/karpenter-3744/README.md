# karpenter-3744: termination polling call counts

Pinned: kubernetes-sigs/karpenter `108290a0e80fe011a473814b9b8c67acae5d023e` (clone at /home/user/upstream/kubernetes-sigs__karpenter),
aws/karpenter-provider-aws `v1.16.1-0.20261224210513-61aa61e32dae` (Go module, built against core v1.16.0). Go 1.27.5.
Counts are deterministic: virtual time (`testing/synctest`) and fixed seeds. No cluster and no cloud account.

| Path | What it does |
|---|---|
| `core-callcount/` | Runs the REAL `node.termination` and `nodeclaim.lifecycle` reconcilers with a controller-runtime fake client and counts provider `Delete`/`Get` calls for one node whose instance takes T seconds to vanish |
| `aws-batcher-sim/` | Runs the REAL AWS `instance.DefaultProvider.Delete` and `pkg/batcher` against an in-memory EC2; models core's requeue loop and compares requeue policies |
| `overlay/` | Investigation prototype only (AI-written, not a proposed patch): requeue = clamp(elapsed/4, 5 s, 30 s) from the `InstanceTerminating` transition time |

```bash
export GOMAXPROCS=2 GOFLAGS=-mod=mod
D=/home/user/Oss/oss-engineering/investigations/karpenter-3744
cd $D/core-callcount
go test -run TestCallCounts -count=1 -v .                                      # out-baseline.log
go test -overlay ../overlay/overlay.json -run TestCallCounts -count=1 -v .     # out-overlay.log
cd $D/aws-batcher-sim
go test -run TestPolicies    -count=1 -v .    # out-policies.log   (about 40 s)
go test -run TestSensitivity -count=1 -v .    # out-sensitivity.log

# Project suites (need envtest binaries 1.36.0 from the kubernetes-sigs/controller-tools releases)
export KUBEBUILDER_ASSETS=<dir with etcd, kube-apiserver, kubectl> GOFLAGS=-mod=readonly
cd /home/user/upstream/kubernetes-sigs__karpenter
go test -p 1 -count=1 ./pkg/controllers/node/termination/ ./pkg/controllers/nodeclaim/lifecycle/                                    # suite-baseline.log
go test -p 1 -count=1 -overlay $D/overlay/overlay.json ./pkg/controllers/node/termination/ ./pkg/controllers/nodeclaim/lifecycle/   # suite-overlay.log
```

Reading the output: "DI" is DescribeInstances. In the `1s/5s window` rows the "fallbk" column is a misclassification of ordinary
single-ID calls (that model has no fallback); use the total. Totals are divided by the 10 minute arrival window.
