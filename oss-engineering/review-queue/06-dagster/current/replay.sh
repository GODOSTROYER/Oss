#!/usr/bin/env bash
# Read the exact commit and use a fresh output path outside any source checkout.
set -euo pipefail
if [[ $# != 3 ]]; then
    echo "usage: bash replay.sh CHECKOUT CASE_DIR NEW_OUTPUT_DIR" >&2
    exit 2
fi
repo=$(realpath "$1")
case_dir=$(realpath "$2")
out=$(realpath -m "$3")
here=$(cd "$(dirname "$0")" && pwd)
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTEST_ADDOPTS="" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 RAYON_NUM_THREADS=1
unset PYTHONOPTIMIZE PYTHONPATH
revision=f368dc5fc892f5de8ebfe2dd7d39fe668da0ef12
mkdir -- "$out"
mkdir "$out/base" "$out/tmp" "$out/instance"
export DAGSTER_RECORD_DEFENSIVE_CHECKS=true DAGSTER_HOME="$out/instance" TMPDIR="$out/tmp"
printf 'telemetry:\n  enabled: false\n' > "$DAGSTER_HOME/dagster.yaml"
tests=python_modules/dagster/dagster_tests
# A disposable Git index avoids changing the checkout or fetching unrelated blobs.
source_git() {
    GIT_INDEX_FILE="$out/replay.index" git -C "$repo" -c core.sparseCheckout=false "$@"
}
source_git read-tree "$revision"
source_git ls-tree -r -z --name-only "$revision" -- pyproject.toml config/ruff.toml \
    python_modules/dagster/{pyproject.toml,dagster} python_modules/dagster-pipes/dagster_pipes \
    python_modules/libraries/dagster-shared/dagster_shared \
    "$tests"/{__init__.py,freshness_tests} \
    "$tests"/core_tests/{__init__.py,host_representation_tests/{__init__.py,test_external_data.py}} \
    "$tests"/utils_tests/{__init__.py,test_cronstring.py} \
    "$tests"/scheduler_tests/{__init__.py,test_cron_string_iterator.py,test_schedule_iterator.py} |
    source_git checkout-index -z --stdin --prefix="$out/base/"
cd "$out"
cp -R base after
files=(
    python_modules/dagster/dagster/_core/definitions/freshness.py
    python_modules/dagster/dagster/_utils/schedules.py
    "$tests/freshness_tests/test_internal_freshness.py"
)
echo "Dagster $revision"
python -B -V
python -B -m pytest --version
ruff --version
(
    cd after
    echo "Unmodified files"
    sha256sum "${files[@]}"
    git apply --check --whitespace=error "$case_dir/change.diff"
    git apply --whitespace=error "$case_dir/change.diff"
    echo "Patched files"
    sha256sum "${files[@]}"
    ruff format --check "${files[@]}"
    ruff check "${files[@]}"
)

modules() {
    local p="$out/$1/python_modules"
    printf '%s' "$p/dagster:$p/libraries/dagster-shared:$p/dagster-pipes"
}
suite="$out/after/$tests"
run_tests() {
    python -B -m pytest -q -o addopts= --import-mode=importlib --tb=short "$@"
}
for version in base after; do
    export PYTHONPATH="$(modules "$version")"
    python -B - "$version" <<'PY'
from pathlib import Path
import sys

import dagster
import dagster_pipes
import dagster_shared

root = Path(sys.argv[1], "python_modules").resolve()
for module in (dagster, dagster_shared, dagster_pipes):
    src = Path(module.__file__).resolve()
    assert src.is_relative_to(root), src
print(sys.argv[1], "loaded all three source packages from archive")
PY
    run_tests --confcutdir="$suite/freshness_tests" "$suite/freshness_tests/test_internal_freshness.py" \
        > "focused-$version.log" 2>&1 && rc=0 || rc=$?
    tail -n 1 "focused-$version.log"
    if [[ $version = base ]]; then
        test "$rc" = 1
        grep -Fq "6 failed, 27 passed" focused-base.log
        test "$(grep -Fc "Called 2 times." focused-base.log)" = 6
        test "$(grep -Ec '^FAILED .*::test_cron_policy_interval_without_sampling\[' focused-base.log)" = 6
        grep '^FAILED ' focused-base.log | sed -E 's#^.*::test_cron_policy_interval#FAILED test_cron_policy_interval#'
    else
        test "$rc" = 0
        grep -Fq "33 passed" focused-after.log
    fi
    python -B "$case_dir/timezones.py" "$version" > "zones-$version.log"
done
cmp zones-base.log zones-after.log
tail -n 1 zones-after.log
echo "Cron utilities and iterator"
run_tests --noconftest "$suite/utils_tests/test_cronstring.py" \
    "$suite/scheduler_tests/test_cron_string_iterator.py" | tee cron.log
echo "Schedule iterator"
run_tests --noconftest "$suite/scheduler_tests/test_schedule_iterator.py" | tee schedules.log
echo "Asset snapshots"
run_tests --noconftest "$suite/core_tests/host_representation_tests/test_external_data.py" | tee snapshots.log
python -B "$case_dir/bounds/bounds.py" | tee bounds.log
echo "Freshness evaluators"
run_tests -p pytest_asyncio.plugin --confcutdir="$suite/freshness_tests" \
    "$suite/freshness_tests/test_freshness_evaluation.py" | tee evaluators.log
echo "Conservative and deferred UTC boundaries"
for version in base after; do
    PYTHONPATH="$(modules "$version")" python -B "$here/edges.py" "$version" > "edges-$version.log"
done
cmp edges-base.log edges-after.log
echo "Serialized policy and rejection text matched byte for byte"
sha256sum zones-{base,after}.log edges-{base,after}.log
