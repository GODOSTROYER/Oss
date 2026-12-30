#!/usr/bin/env bash
# Read commits from existing clones. All writes go into a new scratch directory.
set -euo pipefail
if [[ $# != 3 ]]; then
    echo "usage: bash replay.sh MAIN_CHECKOUT PR_CHECKOUT NEW_OUTPUT_DIR" >&2
    echo "   or: bash replay.sh --draft-76706 PR_CHECKOUT NEW_OUTPUT_DIR" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
main=$1
if [[ $main != --draft-76706 ]]; then main=$(realpath "$1"); fi
review=$(realpath "$2")
out=$(realpath -m "$3")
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

exercise() {
    local pair=$1 repo=$2 revision=$3
    local root="$out/$pair" fixtures label side overlay log rc expected
    mkdir "$root"
    git -C "$repo" archive "$revision" -- pyproject.toml uv.lock airflow-core/pyproject.toml \
        airflow-core/src/airflow airflow-core/tests/unit \
        shared task-sdk/src/airflow/sdk task-sdk/pyproject.toml | tar -xf - -C "$root"
    # The repository root omits devel-common from exports. Read its tree directly.
    mkdir "$root/devel-common"
    git -C "$repo" archive "$revision:devel-common" src pyproject.toml | tar -xf - -C "$root/devel-common"
    cd "$root"
    printf '%s %s\n' "$pair" "$revision"
    if [[ $pair == draft ]]; then
        sha256sum -c <<EOF
66e4898efb2e632c18559971f92fdc826fc0cc6eb6d8e4350d1ee7002fee76e7  $src
e8e43740f333a8d25e8f38b16bec10b332dae593abcc481bf3f22cc815ad7f9e  $tests
15ab499740efd52b1c4934ad7ccc61536d7e983c43de11dcb66caad2542ef4e8  $plugin
EOF
    else
        sha256sum -c <<EOF
bd4c54d76008923a82e8db936e1d364ea62a91e83c3049209885482b4dd0cd0d  $src
a71b047fcffa77a5c1b4f9c69aa428d609256c5d9764e3c9ebc0a858c34fec2d  $tests
d074d237be5b0a978d75b18cb9a98c03b75eb8a8aa2f64879ff95483d252b504  $plugin
EOF
    fi
    # Only load the session, Dag factory and bundle fixtures these tests use.
    fixtures="$root/upstream_airflow_fixtures.py"
    if [[ $pair == draft ]]; then
        sed -n '1,65p;1020,1685p;1981,1989p;3283,3312p;3359,3369p' "$plugin" > "$fixtures"
    else
        sed -n '1,66p;1084,1749p;2045,2053p;3363,3392p;3439,3449p' "$plugin" > "$fixtures"
    fi
    run_ruff format "$fixtures"
    run_ruff check --fix "$fixtures"
    git apply --no-index --whitespace=error --include="$tests" "$here/model-refresh.diff"
    local patch="$here/model-refresh.diff" selector=test_data_after_in_place_refresh
    if [[ $pair == draft ]]; then
        git apply --no-index --whitespace=error "$here/review-76706/repopulate.diff"
        patch="$here/review-76706/refresh-event.diff"
        selector+=" or test_data_after_repopulate or test_row_read_again_after_a_rollback"
    fi
    for side in before after; do
        label="$pair-$side"
        if [[ $side == after ]]; then
            git apply --no-index --whitespace=error --include="$src" "$patch"
            run_ruff format --check "$src" "$tests"
            run_ruff check "$src" "$tests"
        fi
        printf '%s\n' "$label"
        sha256sum "$src" "$tests" airflow-core/src/airflow/models/dagbag.py
        overlay="$out/modules-$label"
        mkdir "$overlay"
        cp -rL airflow-core/src/airflow "$overlay/airflow"
        cp -rL task-sdk/src/airflow/sdk "$overlay/airflow/sdk"
        cp "$overlay/airflow/provider_info.schema.json" "$overlay/airflow/sdk/_shared/providers_discovery/"
        export PYTHONPATH="$root:$overlay:$root/devel-common/src"
        if [[ $pair == draft ]]; then
            export PYTHONPATH="$PYTHONPATH:$root/shared/secrets_masker/src"
        fi
        export AIRFLOW_HOME="$out/home-$label" AIRFLOW__CORE__LOAD_EXAMPLES=False
        mkdir "$AIRFLOW_HOME"
        export AIRFLOW__DATABASE__SQL_ALCHEMY_CONN="sqlite:///$AIRFLOW_HOME/airflow.db"
        run_core python -c 'from airflow.utils import db; db.initdb()' > "$out/$label-init.log" 2>&1
        rc=0
        log="$out/$label.log"
        run_test "$tests" -k "$selector" > "$log" 2>&1 || rc=$?
        tail -1 "$log"
        if [[ $side == before ]]; then
            [[ $rc == 1 ]]
            if [[ $pair == draft ]]; then
                grep -q '4 failed, 6 passed, 120 deselected' "$log"
                [[ $(grep -c '^FAILED .*::test_data_after_repopulate' "$log") == 4 ]]
            else
                grep -q '4 failed, 104 deselected' "$log"
            fi
            [[ $(grep -c "^E .*AssertionError: assert 'before' == 'after'" "$log") == 2 ]]
            [[ $(grep -c "^E .*AssertionError: assert 'first.py' == 'moved.py'" "$log") == 2 ]]
        else
            [[ $rc == 0 ]]
            if [[ $pair == draft ]]; then
                grep -q '10 passed, 120 deselected' "$log"
            else
                grep -q '4 passed, 104 deselected' "$log"
            fi
        fi
        local extra=()
        if [[ $pair == draft ]]; then extra=(--repopulate); fi
        run_core python "$here/probe.py" "$overlay" "$out/$label.csv" "${extra[@]}" > "$out/$label-probe.log" 2>&1
        if [[ ${FULL:-0} == 1 && $side == after ]]; then
            # Example Dags require the bundled workday timetable.
            export AIRFLOW__CORE__LOAD_EXAMPLES=True
            log="$out/$label-suite.log"
            run_test "$tests" "$bag" "$helper" "$routes" > "$log" 2>&1
            tail -1 "$log"
            case $pair in
                main) expected=181 ;;
                base) expected=177 ;;
                pr) expected=186 ;;
                draft) expected=196 ;;
            esac
            grep -q " $expected passed," "$log"
        fi
    done
}

if [[ $main == --draft-76706 ]]; then
    exercise draft "$review" 8089c8faa374ba56d5d85b3d4bed5ae07646ffb1
    run_core python "$here/check.py" --draft "$out"
    for side in before after; do
        cmp "$out/draft-$side.csv" "$here/review-76706/draft-$side.csv"
    done
    exit 0
fi
exercise main "$main" 652d726721ae359dbdaa91e7cbc368ea23fa229f
exercise base "$review" b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1
exercise pr "$review" 03a2ae587f94092ebec7bd076781618143d939d3
run_core python "$here/check.py" "$out"
for label in main-{before,after} base-{before,after} pr-{before,after}; do
    cmp "$out/$label.csv" "$here/records/$label.csv"
done
echo "All six comparisons matched."
