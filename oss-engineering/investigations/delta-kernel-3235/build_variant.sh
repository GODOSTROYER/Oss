#!/bin/bash
# usage: build_variant.sh <clone> <out-binary> [patch.py ...]   (restores the clone afterwards)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); clone=$1; out=$2; shift 2
F="kernel/src/incremental_scan/mod.rs kernel/src/log_replay/mod.rs"
trap 'git -C "$clone" checkout -q -- $F' EXIT
for p in "$@"; do python3 "$here/patches/$p" "$clone"; done
git -C "$clone" diff -- $F > "$out.diff"
cd "$here/harness"
CARGO_BUILD_JOBS=2 CARGO_TARGET_DIR="$clone/target-harness" cargo build --release 2>&1 | grep -E "^(warning: unused|error|    Finished)" || true
cp "$clone/target-harness/release/inc-scan-mem" "$out"
