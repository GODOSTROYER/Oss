#!/usr/bin/env bash
# Build a merged, importable copy of airflow-core + task-sdk from a pinned clone (no Breeze, no build hooks).
# The clone itself is never written to.  Usage: setup_overlay.sh CLONE DEST
set -euo pipefail
CLONE=$1; DEST=$2
[ -e "$DEST" ] && { echo "$DEST exists, refusing" >&2; exit 1; }
mkdir -p "$DEST"
cp -rL "$CLONE/airflow-core/src/airflow" "$DEST/airflow"
cp -rL "$CLONE/task-sdk/src/airflow/sdk" "$DEST/airflow/sdk"
# Generated at build time upstream; copied by hand here.
cp "$DEST/airflow/provider_info.schema.json" "$DEST/airflow/sdk/_shared/providers_discovery/"
git -C "$CLONE" rev-parse HEAD > "$DEST/UPSTREAM_SHA"
