# Karpenter polling on 1d3c5062

The existing `change.diff` applied unchanged to [1d3c506231753c815f364bd1d4a0a522a4066b89](https://github.com/kubernetes-sigs/karpenter/tree/1d3c506231753c815f364bd1d4a0a522a4066b89). The [run log](checks.log) records the patch, module and binary hashes. The full `go build ./...` passed. All three affected packages also passed a targeted build and `go vet`. The unfiltered local controller suites ran serially with Ginkgo seed 3744 and fresh Go test executions.

| Suite | Passed |
| --- | ---: |
| Node termination | 32 |
| NodeClaim lifecycle | 87 |
| NodeClaim utilities | 4 |
| Go interval cases | 13 |

The [136 cases](cases.tsv) comprise 123 Ginkgo specs and 13 Go subtests. This count excludes their four parent tests. All Ginkgo cases passed on the first attempt without skips or pending cases. The termination suite’s local control plane restarted once during setup. [The report reader](check.py) checks the suite names, seed, selection, individual outcomes and attempts before extracting a stable table from the native reports.

The selected module declares Go 1.26.12. This run used Go 1.27.5 on Linux amd64 with one logical CPU. Each package started an isolated local Kubernetes API server and etcd with `USE_EXISTING_CLUSTER=false` and `KUBECONFIG=/dev/null`. This targeted run covered controller behavior and polling bounds without the race detector or a live cluster. The existing restart comparison covers simulated interrupted polls. Estimating cloud API calls and costs takes provider data. The owner still needs to decide whether longer finalizer delays are acceptable.

## Replay

Run `python3 -B check.py` from this directory to verify the saved table against its checksum, counts and test summaries. This check uses only the Python standard library.

Use a Git clone containing the selected revision, the `13-karpenter` review directory, Go dependencies cached for the pinned `go.mod` and `go.sum`, and Python 3.10 or later. Use [envtest 1.36.2](https://github.com/kubernetes-sigs/controller-tools/releases/tag/envtest-v1.36.2) for Linux amd64. The [locked archive checksum](envtest.sha512) comes from the [controller-tools download index](https://raw.githubusercontent.com/kubernetes-sigs/controller-tools/HEAD/envtest-releases.yaml). The runner checks the Git archive commit, disables the Go module proxy, and uses the supplied local binaries. Local loopback sockets are required.

Run from this directory with a new scratch path outside any Git repository.

```bash
set -eo pipefail
checkout=/path/to/karpenter
case_dir=/path/to/13-karpenter
revision=1d3c506231753c815f364bd1d4a0a522a4066b89
scratch=$(mktemp -d)
git -C "$checkout" archive --format=tar.gz --prefix=source/ "$revision" > "$scratch/source.tar.gz"
archive=envtest-v1.36.2-linux-amd64.tar.gz
url=https://github.com/kubernetes-sigs/controller-tools/releases/download/envtest-v1.36.2
curl -fLsS "$url/$archive" -o "$scratch/$archive"
checksum="$PWD/envtest.sha512"
(cd "$scratch" && sha512sum -c "$checksum" && tar -xzf "$archive")
bash replay.sh "$scratch/source.tar.gz" "$case_dir" "$scratch/controller-tools/envtest" "$scratch/run"
(
    cd "$scratch/run/source"
    export GOWORK=off GOMAXPROCS=1 GOTOOLCHAIN=local GOPROXY=off GOFLAGS=
    export TMPDIR="$scratch/run/tmp" GOTMPDIR="$scratch/run/tmp"
    go build -buildvcs=false -mod=readonly -p 1 ./...
    echo "Full go build ./... passed"
)
python3 -B check.py "$scratch/run" | diff -u cases.tsv -
```

Karpenter reserves upstream issues, pull requests and comments for people. AI assistance was used for this local replay and documentation.
