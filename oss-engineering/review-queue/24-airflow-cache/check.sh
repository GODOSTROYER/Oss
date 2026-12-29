#!/usr/bin/env bash
# Run against two trusted checkouts in a prepared test environment. Uses local SQLite.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
base=$(realpath "$1")
after=$(realpath "$2")
out=$(realpath -m "$3")
: "${UV_PROJECT_ENVIRONMENT:?Point this to an Airflow test environment}"
dev=${DEV_COMMON:-"$after/devel-common/src"}
mkdir "$out"
cd "$after"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
run_core() { uv run --no-sync --project airflow-core "$@"; }
run_mask() { uv run --no-sync --project shared/secrets_masker "$@"; }
export PYTHONPATH="$after/shared/secrets_masker/src:$dev"
run_mask python "$here/mask_equivalence.py" "$base" "$after"
run_mask pytest -q -p pytest_asyncio.plugin -p no:cacheprovider -rsx shared/secrets_masker/tests

# Load only the fixtures these three files need. The full devel plugin
# requires provider build artifacts. Line ranges refer to the pinned source.
fixtures="$out/upstream_airflow_fixtures.py"
sed -n '1,66p;1084,1749p;2045,2053p;3363,3392p;3439,3449p' \
  "$dev/tests_common/pytest_plugin.py" > "$fixtures"
ruff format "$fixtures"
ruff check --fix "$fixtures"
export AIRFLOW__CORE__LOAD_EXAMPLES=False AIRFLOW__CORE__UNIT_TEST_MODE=True
export AIRFLOW__CORE__DEFAULT_TIMEZONE=utc
AIRFLOW__API__SECRET_KEY=$(openssl rand -hex 32)
AIRFLOW__API_AUTH__JWT_SECRET=$(openssl rand -hex 32)
export AIRFLOW__API__SECRET_KEY AIRFLOW__API_AUTH__JWT_SECRET
model=airflow-core/tests/unit/models/test_dagbag.py
helper=airflow-core/tests/unit/api_fastapi/common/test_dagbag.py
endpoint=airflow-core/tests/unit/api_fastapi/core_api/routes/public/test_tasks.py
for side in base after compressed; do
    root=$after
    if [[ $side == base ]]; then root=$base; fi
    bash "$here/../../investigations/airflow-66158/setup_overlay.sh" "$root" "$out/$side"
    export PYTHONPATH="$out:$out/$side:$dev" AIRFLOW_HOME="$out/db-$side"
    mkdir "$AIRFLOW_HOME"
    export AIRFLOW__DATABASE__SQL_ALCHEMY_CONN="sqlite:///$AIRFLOW_HOME/airflow.db"
    export AIRFLOW__CORE__COMPRESS_SERIALIZED_DAGS=False
    files=("$model" "$helper" "$endpoint")
    if [[ $side == compressed ]]; then
        export AIRFLOW__CORE__COMPRESS_SERIALIZED_DAGS=True
        files=("$model")
    elif [[ $side == base ]]; then
        files=("$model" "$endpoint" -k 'read_only_latest or reuse_the_latest')
    fi
    run_core python -c 'import os
from airflow.models import serialized_dag
from airflow.utils import db
assert serialized_dag._COMPRESS_SERIALIZED_DAGS == (os.environ["AIRFLOW__CORE__COMPRESS_SERIALIZED_DAGS"] == "True")
db.initdb()'
    status=0
    run_core pytest --confcutdir=airflow-core/tests/unit -p upstream_airflow_fixtures \
        -p pytest_asyncio.plugin -p pytest_timeout --timeout=120 -o cache_dir="$out/cache-$side" \
        -o pythonpath=airflow-core/tests -o addopts='' -vv "${files[@]}" \
        > "$out/$side.log" 2>&1 || status=$?
    tail -n 2 "$out/$side.log"
    if [[ $side == base ]]; then
        [[ $status == 1 ]]
        grep -q '12 failed' "$out/$side.log"
        [[ $(grep -c "^E .*TypeError: .*unexpected keyword argument 'read_only'" "$out/$side.log") == 11 ]]
        grep -q 'Called 2 times' "$out/$side.log"
    else
        [[ $status == 0 ]]
    fi
done
for side in base after; do
    run_core python "$here/overlap.py" "$out/$side"
    run_core python "$here/retained.py" "$out/$side"
done
