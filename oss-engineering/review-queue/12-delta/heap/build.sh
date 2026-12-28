#!/usr/bin/env bash
# Use a shared target directory for dependencies, force recompilation of the kernel itself.
set -euo pipefail
out=$(cd "${1:?supply the directory created by prepare.sh}" && pwd)
shift
export CARGO_TARGET_DIR=${CARGO_TARGET_DIR:-"$out/target"}
mkdir -p "$CARGO_TARGET_DIR"
CARGO_TARGET_DIR=$(cd "$CARGO_TARGET_DIR" && pwd)
for side in base after; do
    (
        cd "$out/$side"
        touch kernel/src/lib.rs kernel/heap_3235.rs
        cargo build --locked -p delta_kernel --example heap_3235 --features adaptive-metadata-in-dev "$@"
    )
    cp "$CARGO_TARGET_DIR/debug/examples/heap_3235" "$out/$side-probe"
done
if cmp -s "$out/base-probe" "$out/after-probe"; then
    echo 'Unexpected identical binaries' >&2
    exit 1
fi
