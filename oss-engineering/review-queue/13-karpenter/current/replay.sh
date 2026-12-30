#!/usr/bin/env bash
# Use an existing source archive and a directory of local envtest binaries.
set -euo pipefail
if [[ $# != 4 ]]; then
    echo "usage: bash replay.sh SOURCE.tar.gz CASE_DIR ENVTEST_BIN_DIR NEW_OUTPUT_DIR" >&2
    exit 2
fi
archive=$(realpath "$1")
case_dir=$(realpath "$2")
assets=$(realpath "$3")
out=$(realpath -m "$4")
revision=1d3c506231753c815f364bd1d4a0a522a4066b89

mkdir -- "$out"
cd "$out"
mkdir source tmp
export TMPDIR="$out/tmp" GOTMPDIR="$out/tmp"
export GOWORK=off GOMAXPROCS=1 GOTOOLCHAIN=local GOPROXY=off GOFLAGS=
export KUBEBUILDER_ASSETS="$assets" KUBECONFIG=/dev/null USE_EXISTING_CLUSTER=false K8S_VERSION=1.36.2
unset TEST_ASSET_KUBE_APISERVER TEST_ASSET_ETCD TEST_ASSET_KUBECTL
unset KUBERNETES_SERVICE_HOST KUBERNETES_SERVICE_PORT KUBERNETES_MASTER KUBERNETES_PORT

gzip -dc "$archive" > source.tar
test "$(git get-tar-commit-id < source.tar)" = "$revision"
echo "Karpenter $revision"
tar -xf source.tar --strip-components=1 -C source
cd source
git apply --check --whitespace=error "$case_dir/change.diff"
git apply --whitespace=error "$case_dir/change.diff"
echo "Patch and patched files"
(cd "$case_dir" && sha256sum change.diff)
sha256sum go.mod go.sum pkg/controllers/{node/termination,nodeclaim/lifecycle}/controller.go \
    pkg/utils/nodeclaim/{nodeclaim.go,suite_test.go}
go version
echo "KUBECONFIG=$KUBECONFIG USE_EXISTING_CLUSTER=$USE_EXISTING_CLUSTER K8S_VERSION=$K8S_VERSION"
(
    cd "$assets"
    sha256sum etcd kube-apiserver kubectl
    ./etcd --version
    ./kube-apiserver --version | grep -Fx "Kubernetes v$K8S_VERSION"
    ./kubectl version --client | grep -Fx "Client Version: v$K8S_VERSION"
)

packages=(./pkg/controllers/node/termination ./pkg/controllers/nodeclaim/lifecycle ./pkg/utils/nodeclaim)
for package in "${packages[@]}"; do
    name=$(basename "$package")
    echo "Testing $package"
    go test -buildvcs=false -mod=readonly -p 1 -count=1 -timeout 35m -v "$package" \
        -args -ginkgo.seed=3744 -ginkgo.no-color -ginkgo.json-report="$out/$name.json" \
        > "$out/$name.log" 2>&1 || { tail -n 35 "$out/$name.log" >&2; exit 1; }
    grep -E '^(Ran [0-9]|SUCCESS!|--- PASS: |ok[[:space:]])' "$out/$name.log"
done
go build -buildvcs=false -mod=readonly -p 1 "${packages[@]}"
echo "Targeted build passed"
go vet -buildvcs=false -mod=readonly -p 1 "${packages[@]}"
echo "Targeted vet passed"
