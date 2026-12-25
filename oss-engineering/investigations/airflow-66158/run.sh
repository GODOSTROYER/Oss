#!/usr/bin/env bash
# Usage: run.sh script.py [args]   Needs OVERLAY (see setup_overlay.sh) and VENV.
set -euo pipefail
: "${OVERLAY:?}" "${VENV:=/home/user/venvs/airflow-66158}"
export AIRFLOW_HOME=${AIRFLOW_HOME:-$(mktemp -d)} PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$OVERLAY
export AIRFLOW__CORE__LOAD_EXAMPLES=False AIRFLOW__LOGGING__BASE_LOG_FOLDER=$AIRFLOW_HOME/logs
exec "$VENV/bin/python" "$@"
