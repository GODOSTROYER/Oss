#!/usr/bin/env bash
# Use the current Airflow Git object store without touching the working tree.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo 'usage: bash replay.sh AIRFLOW_CHECKOUT NEW_OUTPUT_DIR' >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
repo=$(realpath "$1")
out=$(realpath -m "$2")
cache=${CACHE_CASE:-$(dirname "$here")}
reader=${READER_CASE:-$(dirname "$cache")/14-airflow-reader}
revision=f458d6055395772550d19703b51e67251ab05799
: "${UV_PROJECT_ENVIRONMENT:?Set the absolute path to the Airflow test environment}"
[[ $UV_PROJECT_ENVIRONMENT == /* && -x "$UV_PROJECT_ENVIRONMENT/bin/python" ]]
umask 077
for var in "${!AIRFLOW_@}" "${!_AIRFLOW_@}"; do
    unset "$var"
done
export GIT_NO_LAZY_FETCH=1 NO_COLOR=1

root="$out/source"
files="$out/files"
plugin=devel-common/src/tests_common/pytest_plugin.py
sdk=task-sdk/src/airflow/sdk/execution_time/supervisor.py
sdk_tests=task-sdk/tests/task_sdk/execution_time/test_supervisor.py
model=airflow-core/src/airflow/models/serialized_dag.py
model_tests=airflow-core/tests/unit/models/test_serialized_dag.py
mask=shared/secrets_masker/src/airflow_shared/secrets_masker/secrets_masker.py
mask_tests=shared/secrets_masker/tests/secrets_masker/test_secrets_masker.py
bag=airflow-core/tests/unit/models/test_dagbag.py
helper=airflow-core/tests/unit/api_fastapi/common/test_dagbag.py
routes=airflow-core/tests/unit/api_fastapi/core_api/routes/public/test_tasks.py
sockets=task-sdk/tests/task_sdk/execution_time/test_reader_sockets.py
sources=("$sdk" "$model" "$mask")
tests=("$sdk_tests" "$model_tests" "$mask_tests")
reader_test="$reader/tail/test.diff"
patches=("$reader/tail/once.diff" "$cache/model-refresh/model-refresh.diff" "$cache/log-fields.diff")
test_patches=("$reader_test" "${patches[1]}" "${patches[2]}")
export TMPDIR="$files/tmp" PYTHONPYCACHEPREFIX="$files/pycache"
export UV_CACHE_DIR="$files/uv" RUFF_CACHE_DIR="$files/ruff" UV_OFFLINE=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTEST_ADDOPTS=""
unset PYTHONOPTIMIZE PYTHONDONTWRITEBYTECODE PYTHONPATH
export AIRFLOW__CORE__UNIT_TEST_MODE=True AIRFLOW__CORE__DEFAULT_TIMEZONE=utc
export AIRFLOW__CORE__COMPRESS_SERIALIZED_DAGS=False
export AIRFLOW__CORE__LOAD_EXAMPLES=False
AIRFLOW__API__SECRET_KEY=$(openssl rand -hex 32)
AIRFLOW__API_AUTH__JWT_SECRET=$(openssl rand -hex 32)
export AIRFLOW__API__SECRET_KEY AIRFLOW__API_AUTH__JWT_SECRET
run_core() { uv run --no-sync --project airflow-core "$@"; }
run_ruff() { UV_PROJECT_ENVIRONMENT="${RUFF_ENV:-$UV_PROJECT_ENVIRONMENT}" run_core ruff "$@"; }

mkdir "$out"
mkdir -p "$root/devel-common" "$root/dev" "$files/tmp"
git -C "$repo" archive "$revision" -- pyproject.toml uv.lock airflow-core/pyproject.toml \
    airflow-core/src/airflow airflow-core/tests/unit shared task-sdk/pyproject.toml \
    task-sdk/src/airflow/sdk task-sdk/tests \
    ':(exclude)shared/secrets_masker/tests/conftest.py' \
    ':(exclude)task-sdk/tests/conftest.py' \
    ':(exclude)task-sdk/tests/task_sdk/conftest.py' \
    ':(exclude)task-sdk/tests/task_sdk/execution_time/conftest.py' | tar -xf - -C "$root"
git -C "$repo" archive "$revision:devel-common" src pyproject.toml | tar -xf - -C "$root/devel-common"
git -C "$repo" show "$revision:dev/pyproject.toml" > "$root/dev/pyproject.toml"
cd "$root"
echo "Airflow $revision"
sha256sum "${sources[@]}" "${tests[@]}" "$plugin"

sha256sum -c --quiet <<EOF
c4f6c0adafdfad0f4737cbec44e35f319e294b352b6abe13d561cc47478f9d31  $reader_test
673a1ff5e0dd518eb7f0ca2de4f0170e78e4da9c50fd79003902bef9818a57e0  ${patches[0]}
711a8859fcb885590c65a68803c928ebb8b2ef883179fd63eb291e0406627b61  ${patches[1]}
f8a453b18b67866f3b8dc30da24f708a9f36adfeddd65ca099d941b9b89b59b9  ${patches[2]}
2f240ca2a7d58a85783f4630da37f217ba7ec485c0fbb169ca27471d5065cc30  $reader/current/socket_cases.py
EOF
cp "$here/flow.py" dev/flow.py
run_ruff format --check dev/flow.py
run_ruff check dev/flow.py
test "$(sha256sum < "$plugin" | cut -d' ' -f1)" = d074d237be5b0a978d75b18cb9a98c03b75eb8a8aa2f64879ff95483d252b504
# Core uses only the pinned session and Dag factory fixtures. Scope the SDK's
# structlog caplog replacement to the SDK tests to preserve pytest's stdlib caplog elsewhere.
sed -n '1,66p;1084,1749p;2045,2053p;3363,3392p;3439,3449p' "$plugin" > dev/upstream_airflow_fixtures.py
logconf=task-sdk/tests/task_sdk/execution_time/conftest.py
sed -n '1,19p;22p;26p;29s/ExitStack, //p;34,35p;2626,2741p;2743,2763p' "$plugin" > "$logconf"
run_ruff format dev/upstream_airflow_fixtures.py "$logconf"
run_ruff check --fix dev/upstream_airflow_fixtures.py "$logconf" > "$files/fixture-imports.log"
run_ruff check dev/upstream_airflow_fixtures.py "$logconf"
cp "$reader/current/socket_cases.py" "$sockets"
git apply --no-index --whitespace=error --check "$reader_test"
for i in 0 1 2; do
    git apply --no-index --whitespace=error --check "${patches[i]}"
    git apply --no-index --whitespace=error --include="${tests[i]}" "${test_patches[i]}"
done
export PYTHONPATH="$root/dev"
uv --version
run_ruff --version
run_core python - <<'PY'
import importlib.metadata
import platform

print("Python", platform.python_version())
for name in (
    "apache-airflow-core", "apache-airflow-task-sdk", "apache-airflow-providers-standard",
    "pytest", "pytest-asyncio", "pytest-mock", "pytest-timeout", "time-machine", "SQLAlchemy", "structlog",
):
    print(name, importlib.metadata.version(name))
PY

scope() {
    label=$1
    modules="$files/modules-$label"
    export AIRFLOW_HOME="$files/home-$label"
    export AIRFLOW__CORE__DAGS_FOLDER="$AIRFLOW_HOME/dags"
    export AIRFLOW__DATABASE__SQL_ALCHEMY_CONN="sqlite:///$AIRFLOW_HOME/airflow.db"
    export EXPECTED_SUPERVISOR="$modules/airflow/sdk/execution_time/supervisor.py"
    export PYTHONPATH="$modules:$root/dev:$root/devel-common/src:$root/task-sdk/tests:$root/shared/secrets_masker/src"
}

prepare() {
    mkdir -p "$modules" "$AIRFLOW__CORE__DAGS_FOLDER"
    cp -rL airflow-core/src/airflow "$modules/airflow"
    cp -rL task-sdk/src/airflow/sdk "$modules/airflow/sdk"
    cp "$modules/airflow/provider_info.schema.json" "$modules/airflow/sdk/_shared/providers_discovery/"
    cmp "$sdk" "$EXPECTED_SUPERVISOR"
    cmp "$model" "$modules/airflow/models/serialized_dag.py"
    cmp "$mask" "$modules/airflow/sdk/_shared/secrets_masker/secrets_masker.py"
    cmp "$mask" "$modules/airflow/_shared/secrets_masker/secrets_masker.py"
    AIRFLOW__CORE__LOAD_EXAMPLES=False run_core python -c 'from airflow.utils import db; db.initdb()' \
        > "$files/$label-init.log" 2>&1
}

suite() {
    # Check lazy Kubernetes imports in the shared suite before core loads example Dags.
    AIRFLOW__CORE__LOAD_EXAMPLES=True run_core pytest --confcutdir=airflow-core/tests/unit \
        -p upstream_airflow_fixtures -p pytest_asyncio.plugin -p pytest_mock -p pytest_timeout \
        -p time_machine --timeout=120 -o cache_dir="$files/pytest-$label" \
        -o pythonpath=airflow-core/tests -o addopts='' --tb=short --show-capture=no -vv \
        shared/secrets_masker/tests "$model_tests" "$bag" "$helper" "$routes" \
        "$sdk_tests::TestMakeBufferedSocketReader" \
        "$sdk_tests::TestLengthPrefixedFrameReader" \
        "$sdk_tests::test_process_log_messages_from_subprocess" \
        "$sdk_tests::test_process_log_messages_keeps_line_with_invalid_timestamp" \
        "$sdk_tests::test_process_log_messages_closed_logger_is_skipped" \
        "$sdk_tests::test_forward_to_log_closed_logger_is_skipped" \
        "$sdk_tests::test_process_log_messages_unexpected_value_error_is_reraised" \
        "$sdk_tests::test_cleanup_sockets_after_kill_drains_logs_but_not_requests" \
        "$sockets" "$@"
}


exercise() {
    local rc=0 logfile
    scope "$1"
    echo "$label"
    prepare
    run_core python dev/flow.py "$files" "$label" > "$files/flow-$label.log" 2>&1
    cat "$files/flow-$label.csv"
    logfile="$files/$label.log"
    suite > "$logfile" 2>&1 || rc=$?
    tail -1 "$logfile"
    grep -q '::test_exc_tb XFAIL ' "$logfile"
    [[ $(grep -c ' XFAIL ' "$logfile") == 1 ]]
    sed -nE 's/^(airflow-core|task-sdk|shared)(.*\.py::.*) (PASSED|FAILED|XFAIL) +\[.*$/\1\2/p' \
        "$logfile" | LC_ALL=C sort > "$files/$label.ids"
    [[ $(wc -l < "$files/$label.ids") == 428 ]]
    cut -d: -f1 "$files/$label.ids" | uniq -c
    if [[ $label == before ]]; then
        [[ $rc == 1 ]]
        grep -q '8 failed, 419 passed, 1 xfailed' "$logfile"
        [[ $(grep -c '^airflow-core/.*::test_data_after_in_place_refresh.* FAILED ' "$logfile") == 4 ]]
        [[ $(grep -c "^E .*AssertionError: assert 'before' == 'after'" "$logfile") == 2 ]]
        [[ $(grep -c "^E .*AssertionError: assert 'first.py' == 'moved.py'" "$logfile") == 2 ]]
        for test in many_complete_lines_do_not_copy_each_remaining_suffix reuses_log_field_decisions_but_still_redacts_values \
                log_field_cache_tracks_config_changes log_field_cache_excludes_arbitrary_keys; do
            grep -Fq "::test_$test FAILED " "$logfile"
        done
        grep -Fq 'assert 68832 <= 708' "$logfile"
        grep -Fq "Called 12 times." "$logfile"
        grep -Fq "Called 4 times." "$logfile"
        grep -Fq "has no attribute '_log_field_cache'" "$logfile"
        grep -E '^(airflow-core|task-sdk|shared).* (FAILED|XFAIL) ' "$logfile"
        grep -E '^E +[A-Za-z]+Error:' "$logfile" | cut -c1-180
    else
        [[ $rc == 0 ]]
        grep -q '427 passed, 1 xfailed' "$logfile"
        cmp "$files/before.ids" "$files/after.ids"
        echo "Same 428 test IDs before and after."
        sha256sum < "$files/after.ids"
    fi
}

exercise before
for i in 0 1 2; do
    git apply --no-index --whitespace=error --include="${sources[i]}" "${patches[i]}"
done
sha256sum "${sources[@]}" "${tests[@]}"
run_ruff format --check "${sources[@]}" "${tests[@]}"
run_ruff check "${sources[@]}" "${tests[@]}"
exercise after
