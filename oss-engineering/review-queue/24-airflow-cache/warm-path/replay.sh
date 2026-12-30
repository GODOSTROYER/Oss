#!/usr/bin/env bash
# Read the original PR head from a local clone. All writes go into a new scratch directory.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo "usage: bash replay.sh PR_CHECKOUT NEW_OUTPUT_DIR" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
model="$here/../model-refresh"
repo=$(realpath "$1")
out=$(realpath -m "$2")
: "${UV_PROJECT_ENVIRONMENT:?Set an absolute path to the prepared Airflow test environment}"
[[ $UV_PROJECT_ENVIRONMENT == /* && -x "$UV_PROJECT_ENVIRONMENT/bin/python" ]]
mkdir "$out"
export TMPDIR="$out" PYTHONPYCACHEPREFIX="$out/pycache"
export UV_CACHE_DIR="$out/uv" RUFF_CACHE_DIR="$out/ruff"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTEST_ADDOPTS=""
unset PYTHONOPTIMIZE
export AIRFLOW__CORE__UNIT_TEST_MODE=True AIRFLOW__CORE__DEFAULT_TIMEZONE=utc
export AIRFLOW__CORE__COMPRESS_SERIALIZED_DAGS=False
AIRFLOW__API__SECRET_KEY=$(openssl rand -hex 32)
AIRFLOW__API_AUTH__JWT_SECRET=$(openssl rand -hex 32)
export AIRFLOW__API__SECRET_KEY AIRFLOW__API_AUTH__JWT_SECRET
src=airflow-core/src/airflow/models/serialized_dag.py
tests=airflow-core/tests/unit/models/test_serialized_dag.py
bag=airflow-core/tests/unit/models/test_dagbag.py
helper=airflow-core/tests/unit/api_fastapi/common/test_dagbag.py
routes=airflow-core/tests/unit/api_fastapi/core_api/routes/public/test_tasks.py
plugin=devel-common/src/tests_common/pytest_plugin.py

run_core() { uv run --no-sync --project airflow-core "$@"; }
run_ruff() { UV_PROJECT_ENVIRONMENT="${RUFF_ENV:-$UV_PROJECT_ENVIRONMENT}" run_core ruff "$@"; }
run_test() {
    run_core pytest --confcutdir=airflow-core/tests/unit -p upstream_airflow_fixtures \
        -p pytest_asyncio.plugin -p pytest_mock -p pytest_timeout --timeout=120 -o cache_dir="$out/pytest-$label" \
        -o pythonpath=airflow-core/tests -o addopts='' --tb=short --show-capture=no -vv "$@"
}

revision=03a2ae587f94092ebec7bd076781618143d939d3
root="$out/pr"
overlay="$out/modules"
reader=airflow-core/src/airflow/models/dagbag.py
faq=airflow-core/docs/faq.rst
config=airflow-core/src/airflow/config_templates/config.yml
mkdir -p "$root/devel-common" "$overlay"
git -C "$repo" archive "$revision" -- pyproject.toml uv.lock airflow-core/pyproject.toml \
    airflow-core/src/airflow airflow-core/tests/unit shared task-sdk/src/airflow/sdk \
    task-sdk/pyproject.toml "$faq" | tar -xf - -C "$root"
git -C "$repo" archive "$revision:devel-common" src pyproject.toml | tar -xf - -C "$root/devel-common"
cd "$root"
echo "PR 80068 · $revision"
sha256sum -c <<EOF
ab077823254eea6f725933e9c7964be11cc5fb98ff17daf94ff5b87a2c128ad5  $reader
219b49ce42efa0131d8817bba9f2baade0dd0a2246427a255693c9e59a3ba3c0  $bag
bd4c54d76008923a82e8db936e1d364ea62a91e83c3049209885482b4dd0cd0d  $src
a71b047fcffa77a5c1b4f9c69aa428d609256c5d9764e3c9ebc0a858c34fec2d  $tests
d074d237be5b0a978d75b18cb9a98c03b75eb8a8aa2f64879ff95483d252b504  $plugin
EOF
# Only load the session, Dag factory and bundle fixtures used here.
sed -n '1,66p;1084,1749p;2045,2053p;3363,3392p;3439,3449p' "$plugin" > upstream_airflow_fixtures.py
run_ruff format upstream_airflow_fixtures.py
run_ruff check --fix upstream_airflow_fixtures.py
cp -rL airflow-core/src/airflow "$overlay/airflow"
cp -rL task-sdk/src/airflow/sdk "$overlay/airflow/sdk"
cp "$overlay/airflow/provider_info.schema.json" "$overlay/airflow/sdk/_shared/providers_discovery/"
export PYTHONPATH="$root:$overlay:$root/devel-common/src" UV_OFFLINE=1
apply_diff() { git apply --no-index --whitespace=error "$@"; }
apply_diff --check "$here/warm-path.diff"
apply_diff "$model/discussion/prewarmed-move.diff"
for label in pr model warm both; do
    expected=0
    case $label in
        model) apply_diff "$model/model-refresh.diff" ;;
        warm)
            apply_diff -R "$model/model-refresh.diff"
            apply_diff "$here/warm-path.diff"
            expected=189
            ;;
        both)
            apply_diff "$model/model-refresh.diff"
            expected=193
            ;;
    esac
    echo "$label"
    run_ruff format --check "$reader" "$src" "$tests" "$bag"
    run_ruff check "$reader" "$src" "$tests" "$bag"
    sha256sum "$reader" "$src" "$tests" "$bag"
    cp "$reader" "$src" "$overlay/airflow/models/"
    cp "$config" "$overlay/airflow/config_templates/"
    export AIRFLOW_HOME="$out/home-$label" AIRFLOW__CORE__LOAD_EXAMPLES=False
    mkdir "$AIRFLOW_HOME"
    export AIRFLOW__DATABASE__SQL_ALCHEMY_CONN="sqlite:///$AIRFLOW_HOME/airflow.db"
    run_core python -c 'from airflow.utils import db; db.initdb()' > "$out/$label-init.log" 2>&1
    log="$out/$label.log"
    rc=0
    run_test "$bag::TestDBDagBag::test_latest_lookup_follows_same_hash_bundle_move" > "$log" 2>&1 || rc=$?
    tail -1 "$log"
    if [[ $expected == 0 ]]; then
        [[ $rc == 1 ]]
        grep -F "E   AssertionError: assert 'first.py' == 'moved.py'" "$log"
    else
        [[ $rc == 0 ]]
        grep -q '1 passed' "$log"
    fi
    run_core python "$model/probe.py" "$overlay" "$out/$label.csv" > "$out/$label-probe.log" 2>&1
    if [[ $expected != 0 ]]; then
        # The example timetable is used by the full serialized Dag tests.
        export AIRFLOW__CORE__LOAD_EXAMPLES=True
        log="$out/$label-suite.log"
        if [[ ${FULL:-0} == 1 ]]; then
            run_test "$tests" "$bag" "$helper" "$routes" > "$log" 2>&1
        else
            run_test "$bag" "$helper" "$routes" > "$log" 2>&1
            expected=85
        fi
        tail -1 "$log"
        grep -q " $expected passed," "$log"
    fi
done
# The model change fixes retained rows. This supplement only changes warm latest lookups.
cmp "$model/records/pr-before.csv" "$out/pr.csv"
cmp "$model/records/pr-after.csv" "$out/model.csv"
for pair in 'pr warm' 'model both'; do
    read -r old new <<< "$pair"
    [[ $(grep -c '^move,.*first\.py$' "$out/$old.csv") == 8 ]]
    sed '/^move,/s/,first\.py$/,moved.py/' "$out/$old.csv" | cmp - "$out/$new.csv"
done
echo "All four 16-case matrices matched."
