#!/usr/bin/env bash
# Run extra clock controls against private copies of the replay modules.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo 'usage: bash controls.sh REPLAY_RESULTS NEW_OUTPUT_DIR' >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
out=$(realpath "$1")
work=$(realpath -m "$2")
: "${UV_PROJECT_ENVIRONMENT:?Set the absolute path of the prepared Airflow test environment}"
mkdir "$work"
export UV_OFFLINE=1 UV_CACHE_DIR="$work/uv" TMPDIR="$work" PYTHONPYCACHEPREFIX="$out/pycache"
export AIRFLOW__CORE__UNIT_TEST_MODE=True AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__DEFAULT_TIMEZONE=utc AIRFLOW__CORE__COMPRESS_SERIALIZED_DAGS=False
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTEST_ADDOPTS=""
unset PYTHONOPTIMIZE
export CONTROL_MODULES="$work/modules"
cp -r "$out/modules" "$CONTROL_MODULES"
cd "$CONTROL_MODULES"
echo "c63416aa56a5553c4c6e7e3d5dda25d93152ed8fa8a8d2012ec34e9d04bcec55  airflow/models/dagbag.py" | sha256sum -c
src=airflow/models/serialized_dag.py
original=bd4c54d76008923a82e8db936e1d364ea62a91e83c3049209885482b4dd0cd0d
patched=022994f0d240f8d06fc4393e1b61f41387dc20463580b9bc1fba39434311805f
toggle() {
    git apply --no-index --whitespace=error -p3 --include="$src" "$@" "$here/../model-refresh/model-refresh.diff"
}
if echo "$patched  $src" | sha256sum --check --status; then
    toggle -R
fi
root="$out/pr"
export PYTHONPATH="$CONTROL_MODULES:$root:$root/devel-common/src"
toggle_source() {
    git apply --no-index --whitespace=error -p3 --include=airflow/models/dagbag.py \
        --include=airflow/config_templates/config.yml "$@" "$here/warm-path.diff"
}
toggle_source -R
for label in pr model warm both; do
    echo "$label"
    case $label in
        model|both) toggle ;;
        warm) toggle -R; toggle_source ;;
    esac
    if [[ $label == pr || $label == warm ]]; then
        echo "$original  $src" | sha256sum -c
    else
        echo "$patched  $src" | sha256sum -c
    fi
    sha256sum airflow/models/dagbag.py
    export AIRFLOW_HOME="$work/home-$label"
    mkdir "$AIRFLOW_HOME"
    cp "$out/home-pr/airflow.db" "$AIRFLOW_HOME/airflow.db"
    export AIRFLOW__DATABASE__SQL_ALCHEMY_CONN="sqlite:///$AIRFLOW_HOME/airflow.db"
    log="$work/$label.log"
    rc=0
    (
        cd "$root"
        uv run --project airflow-core --no-sync pytest --noconftest -c airflow-core/pyproject.toml \
            -p upstream_airflow_fixtures -p pytest_asyncio.plugin -p pytest_mock -p pytest_timeout \
            --timeout=120 -o cache_dir="$work/pytest-$label" -o pythonpath=airflow-core/tests \
            -o addopts='' --tb=short --show-capture=no -vv "$here/test_latest_controls.py"
    ) > "$log" 2>&1 || rc=$?
    tail -1 "$log"
    if [[ $label == pr || $label == model ]]; then
        [[ $rc == 1 ]]
        grep -q '12 failed' "$log"
        [[ $(grep -c "^E .*AssertionError: assert 'first.py' == 'moved.py'" "$log") == 12 ]]
    else
        [[ $rc == 0 ]]
        grep -q '12 passed' "$log"
        [[ $(grep -c 'identical-.*].* PASSED ' "$log") == 4 ]]
    fi
done
echo "All fixed-clock outcomes matched."
(
    cd "$root"
    uv run --project airflow-core --no-sync python "$here/cost.py" "$work/cost.csv"
) > "$work/cost.log" 2>&1
[[ $(wc -l < "$work/cost.csv") == 64 ]]
echo "Recorded seven CPU samples for each method and payload."
