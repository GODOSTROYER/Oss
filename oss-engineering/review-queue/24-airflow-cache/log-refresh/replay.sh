#!/usr/bin/env bash
# Inspect the current shared masker in three disposable project extracts.
set -euo pipefail
: "${OUT:?absolute scratch directory}" "${AIRFLOW:?local Git checkout}" "${UV_PROJECT_ENVIRONMENT:?test environment}"
here=$(cd "$(dirname "$0")" && pwd)
airflow=$(realpath "$AIRFLOW")
work=$(mktemp -d "$OUT/log-fields.XXXXXXXX")
revision=652d726721ae359dbdaa91e7cbc368ea23fa229f
module=shared/secrets_masker
source=$module/src/airflow_shared/secrets_masker/secrets_masker.py
testfile=$module/tests/secrets_masker/test_secrets_masker.py
patch=$here/../log-fields.diff
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
run=(uv run --offline --no-sync --project "$module")
printf 'Files in %s\nAirflow %s\n' "$work" "$revision"
sha256sum < "$patch"
for name in base tests-only after; do
    dir=$work/$name
    mkdir -p "$dir/dev" "$dir/devel-common" "$dir/files"
    cd "$dir"
    git -C "$airflow" archive "$revision" pyproject.toml "$module" | tar -xf -
    # Root .gitattributes excludes devel-common and dev from git archive.
    git -C "$airflow" archive "$revision:devel-common" pyproject.toml src/tests_common | tar -C devel-common -xf -
    git -C "$airflow" show "$revision:dev/pyproject.toml" > dev/pyproject.toml
    git apply --check --whitespace=error "$patch"
    case "$name" in
        tests-only) git apply --whitespace=error --include="$testfile" "$patch"; cmp "$source" "$work/base/$source" ;;
        after) git apply --whitespace=error "$patch"; cmp "$testfile" "$work/tests-only/$testfile" ;;
    esac
    echo "$name"
    sha256sum "$source" "$testfile"
    export PYTHONPATH="$dir/$module/src:$dir/devel-common/src"
    rc=0
    "${run[@]}" pytest -q -p pytest_asyncio.plugin -p no:cacheprovider -rsx "$module/tests" > files/suite.log 2>&1 || rc=$?
    tail -2 files/suite.log
    grep -q 'XFAIL .*test_exc_tb ' files/suite.log
    for key in extra_credential extra__trino__extra_credential; do
        grep -Fq "test_hiding_whole_field_names[$key-True] PASSED" files/suite.log
    done
    if [[ "$name" == tests-only ]]; then
        test "$rc" -eq 1
        test "$(grep -c ' FAILED ' files/suite.log)" = 3
        for test in reuses_log_field_decisions_but_still_redacts_values log_field_cache_tracks_config_changes log_field_cache_excludes_arbitrary_keys; do
            grep -Fq "test_$test FAILED" files/suite.log
        done
    else
        test "$rc" -eq 0
        cp "$here/records.py" dev/
        "${run[@]}" python dev/records.py "$name"
    fi
done
cp "$here/../mask_equivalence.py" "$here/check_lines.py" dev/
"${run[@]}" python dev/mask_equivalence.py "$work/base" "$work/after"
export PYTHONPATH="$PYTHONPATH${COVERAGE_PATH:+:$COVERAGE_PATH}"
"${run[@]}" python dev/check_lines.py "$work/base" > files/coverage.log 2>&1
head -1 files/coverage.log
tail -3 files/coverage.log
