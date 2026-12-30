#!/usr/bin/env bash
# Read an existing Git object and create a private replay directory.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo 'usage: bash replay.sh AIRFLOW_CHECKOUT NEW_OUTPUT_DIR' >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
case_dir=${READER_CASE:-$(dirname "$here")}
repo=$(realpath "$1")
out=$(realpath -m "$2")
: "${UV_PROJECT_ENVIRONMENT:?Set the absolute path of the prepared Airflow test environment}"
[[ $UV_PROJECT_ENVIRONMENT == /* && -x "$UV_PROJECT_ENVIRONMENT/bin/python" ]]
mkdir "$out"
for side in main pr; do (
if [[ $side = main ]]; then
    main=f458d6055395772550d19703b51e67251ab05799
    patch=once.diff
    count=21
else
    main=9edde6f7d28a1afd70ce1e2ee2044e9fa4cb86f9
    patch=on-80165.diff
    count=22
fi
out="$out/$side"
src=task-sdk/src/airflow/sdk/execution_time/supervisor.py
tests=task-sdk/tests/task_sdk/execution_time/test_supervisor.py
plugin=devel-common/src/tests_common/pytest_plugin.py
root="$out/source"
mkdir "$out"
mkdir -p "$root/devel-common" "$out/base/$(dirname "$src")"
export TMPDIR="$out" PYTHONPYCACHEPREFIX="$out/pycache"
export UV_CACHE_DIR="$out/uv" RUFF_CACHE_DIR="$out/ruff"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTEST_ADDOPTS="" UV_OFFLINE=1
unset PYTHONOPTIMIZE
export AIRFLOW__CORE__UNIT_TEST_MODE=True AIRFLOW__CORE__LOAD_EXAMPLES=False

run_sdk() { uv run --project "$root/task-sdk" --no-sync "$@"; }
run_ruff() { UV_PROJECT_ENVIRONMENT="${RUFF_ENV:-$UV_PROJECT_ENVIRONMENT}" run_sdk ruff "$@"; }
echo "Airflow $main"
git -C "$repo" archive "$main" -- pyproject.toml uv.lock airflow-core/pyproject.toml \
    airflow-core/src/airflow shared task-sdk/pyproject.toml task-sdk/src/airflow/sdk task-sdk/tests \
    | tar -xf - -C "$root"
git -C "$repo" archive "$main:devel-common" src pyproject.toml | tar -xf - -C "$root/devel-common"
cd "$root"
if [[ $side = main ]]; then
sha256sum -c <<EOF
b7c60a5b07189b53e4de4ed7340180b9e2d40c5701742af81c4bb7c71b015d43  $src
62c76938623a8753d0653e7a7f5dea3f4123e8cca4c318c6be0c7bfd1757ef95  $tests
d074d237be5b0a978d75b18cb9a98c03b75eb8a8aa2f64879ff95483d252b504  $plugin
EOF
else
sha256sum -c <<EOF
85167dad877db0c9800cca0cf50e4a8d8487a6531ac3038a012b4d9d5fd48cd1  $src
18eb83b402fd899d048367a8a50b1b4ec96427d970c378af310f3f739be5cb12  $tests
d074d237be5b0a978d75b18cb9a98c03b75eb8a8aa2f64879ff95483d252b504  $plugin
EOF
fi
git apply --no-index --whitespace=error --check "$here/test.diff" "$here/$patch"
cp "$src" "$out/base/$src"

# Load only the upstream logging fixtures and the imports they require.
sed -n '1,19p;22p;26p;29s/ExitStack, //p;34,35p;2626,2741p;2743,2763p' "$plugin" > upstream_log_fixtures.py
run_ruff format upstream_log_fixtures.py
run_ruff check --fix upstream_log_fixtures.py
live=task-sdk/tests/task_sdk/execution_time/test_reader_sockets.py
cp "$case_dir/current/socket_cases.py" "$live"
run_ruff format --check "$live"
run_ruff check "$live"

run_tests() {
    local stage=$1
    shift
    run_sdk python -m pytest --noconftest -o addopts= -o cache_dir="$out/pytest-$stage" \
        -p upstream_log_fixtures -p pytest_mock -p pytest_asyncio.plugin -p time_machine \
        -p pytest_timeout --timeout=90 --tb=short --show-capture=no -vv \
        "$@"
}

exercise() {
    local stage=$1 count=$2 modules=$3 rc=0
    local log="$out/$stage.log"
    export AIRFLOW_HOME="$out/home-$stage"
    export AIRFLOW__CORE__DAGS_FOLDER="$AIRFLOW_HOME/dags"
    mkdir -p "$AIRFLOW__CORE__DAGS_FOLDER"
    export PYTHONPATH="$modules:$root:$root/devel-common/src:$root/task-sdk/tests"
    export EXPECTED_SUPERVISOR="$modules/airflow/sdk/execution_time/supervisor.py"
    cmp "$src" "$EXPECTED_SUPERVISOR"
    echo "$stage"
    sha256sum "$src" "$tests"
    run_tests "$stage" \
        "$tests::TestMakeBufferedSocketReader" \
        "$tests::TestLengthPrefixedFrameReader" \
        "$tests::test_process_log_messages_from_subprocess" \
        "$tests::test_process_log_messages_keeps_line_with_invalid_timestamp" \
        "$tests::test_process_log_messages_closed_logger_is_skipped" \
        "$tests::test_forward_to_log_closed_logger_is_skipped" \
        "$tests::test_process_log_messages_unexpected_value_error_is_reraised" \
        "$tests::test_cleanup_sockets_after_kill_drains_logs_but_not_requests" \
        "$live" > "$log" 2>&1 || rc=$?
    tail -1 "$log"
    if [[ $stage == red ]]; then
        [[ $rc == 1 ]]
        grep -E '^E +.*assert [0-9]+ <= ' "$log"
        grep -q "1 failed, $count passed" "$log"
        grep -q '::test_many_complete_lines_do_not_copy_each_remaining_suffix FAILED' "$log"
    else
        [[ $rc == 0 ]]
    fi
    [[ $(grep -c ' PASSED ' "$log") == "$count" ]]
}

overlay() {
    mkdir "$1"
    cp -rL airflow-core/src/airflow "$1/airflow"
    cp -rL task-sdk/src/airflow/sdk "$1/airflow/sdk"
    cp "$1/airflow/provider_info.schema.json" "$1/airflow/sdk/_shared/providers_discovery/"
}

overlay "$out/original"
git apply --no-index --whitespace=error "$here/test.diff"
exercise red "$count" "$out/original"
git apply --no-index --whitespace=error "$here/$patch"
run_ruff format --check "$src" "$tests"
run_ruff check "$src" "$tests"
overlay "$out/patched"
exercise green "$((count+1))" "$out/patched"
run_sdk python "$case_dir/equivalence.py" "$out/base" "$root"
for variant in base source; do
    run_sdk python "$case_dir/probe.py" "$out/$variant" --slices > "$out/$variant-spans.log"
    echo "$variant"
    grep -- '-bytes ' "$out/$variant-spans.log"
done
); done
python3 -B "$here/check.py" --collect "$out"
