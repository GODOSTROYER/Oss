#!/usr/bin/env bash
# Run in a fresh directory with the two interpreter paths from ../README.md.
set -euo pipefail
: "${OUT:?scratch directory}" "${PY:?NumPy and JAX interpreter}" "${TF:?TensorFlow interpreter}"
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d "$OUT/datasets.XXXXXXXX")
printf 'Replaying in %s\n' "$work"
cd "$work"
mkdir logs
git init --quiet --bare git
base=adb6f8cb62607f6f13440a474a4b02877f81fc72
live=5ab545f9b35dfd85413b17870f54bbf70d357ba6
pr9416=d2ae65c5922a610f96c3e5832446a8d75103e78f
pr9426=3381d7f0cc49cb126295f0fa2ee48d9b3a2be945
git -C git fetch --no-tags --depth=1 "${DATASETS_GIT:-https://github.com/huggingface/datasets.git}" \
    "$base" "$live" "$pr9416" "$pr9426"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TF_NUM_INTRAOP_THREADS=1 TF_NUM_INTEROP_THREADS=1
export TF_CPP_MIN_LOG_LEVEL=2 CUDA_VISIBLE_DEVICES=-1 XLA_FLAGS=--xla_force_host_platform_device_count=2
export HF_DATASETS_OFFLINE=1 HF_HUB_OFFLINE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
unset PYTHONOPTIMIZE
args=(-m pytest -v -o addopts= -p pytest_mock -p pytest_asyncio.plugin --tb=short tests/test_formatting.py)

run_case() {
    local file="$logs/$1" rc=0
    shift
    "$@" > "$file" 2>&1 || rc=$?
    if [[ $rc != "$expected" ]]; then
        tail -n 12 "$file"
        echo "Unexpected exit $rc in $file" >&2
        exit 1
    fi
}

logs="$work/logs"
for tree in base live pr9416 pr9426 our follow; do
    case "$tree" in
        our) id=$base ;;
        follow) id=$pr9426 ;;
        *) id=${!tree} ;;
    esac
    git -C git worktree add --quiet --detach "$work/$tree" "$id"
    cd "$work/$tree"
    test "$(git rev-parse HEAD)" = "$id"
    case "$tree" in
        our) git apply --whitespace=error "$here/../change.diff" ;;
        follow) git apply --whitespace=error "$here/compatibility.diff" ;;
    esac
    git apply --whitespace=error "$here/regression.diff"
    git diff --check
    export PYTHONPATH="$PWD/src"
    expected=0
    if [[ "$tree" == pr9426 ]]; then expected=1; fi
    for mode in jax jax64 tf; do
        exe=$PY
        export JAX_ENABLE_X64=0
        if [[ "$mode" == jax64 ]]; then export JAX_ENABLE_X64=1; fi
        if [[ "$mode" == tf ]]; then exe=$TF; fi
        run_case "$tree-$mode-pytest.log" "$exe" "${args[@]}"
        if [[ "$mode" != tf && -n "${JAX_OLD:-}" && "$tree" =~ ^(base|pr9426|follow)$ ]]; then
            run_case "$tree-$mode-old.log" env PYTHONPATH="$PWD/src:$JAX_OLD" \
                "$PY" "${args[@]}" -k 'jax and (weight_promotion or nested_python_lists)'
        fi
    done
    unset JAX_ENABLE_X64
    case "$tree" in
        pr9416) modes=(numpy) ;;
        pr9426|follow) modes=(numpy jax jax64 tf) ;;
        *) modes=() ;;
    esac
    for mode in "${modes[@]}"; do
        exe=$PY
        if [[ "$mode" == tf ]]; then exe=$TF; fi
        run_case "$tree-$mode-equivalence.log" "$exe" "$here/../equivalence.py" "$mode" "$work/base" --outputs-only
    done
    cd "$work"
done
"$PY" -B "$here/check.py" "$logs"
