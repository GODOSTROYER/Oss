#!/usr/bin/env bash
# Usage: bash replay.sh CLEAN_ARROW PATCHED_ARROW NEW_OUTPUT
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
base=$(cd "$1" && pwd)
after=$(cd "$2" && pwd)
mkdir "$3"
out=$(cd "$3" && pwd)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
    tree=$base
    if [[ $side == after ]]; then tree=$after; fi
    example="$tree/arrow/examples/queue_21_sparse.rs"
    mkdir -p "$(dirname "$example")"
    if [[ -e $example ]]; then
        cmp "$here/sparse.rs" "$example"
    else
        (set -C; cat "$here/sparse.rs" > "$example")
    fi
    (cd "$tree" && CARGO_TARGET_DIR="$out/$side-target" \
        cargo build --locked --release -p arrow --example queue_21_sparse)
    "$out/$side-target/release/examples/queue_21_sparse" > "$out/$side.log"
done
python3 -B "$here/compare.py" "$out/base.log" "$out/after.log" > "$out/results.csv"
