#!/usr/bin/env bash
# Usage: bash replay.sh PARENT_REPOSITORY PR_REPOSITORY NEW_DIR
set -euo pipefail
[[ $# == 3 ]] || exit 2
parent_repo=$(cd "$1" && pwd)
pr_repo=$(cd "$2" && pwd)
here=$(cd "$(dirname "$0")" && pwd)
mkdir "$3"
out=$(cd "$3" && pwd)
export RUSTUP_TOOLCHAIN=nightly-2026-12-16 POLARS_MAX_THREADS=1
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0
export CARGO_TARGET_DIR="$out/target"
unset POLARS_SERIALIZE_LAZYFRAME_MAX_BYTE_SLICE_LEN
for variant in parent pull local; do
    revision=8f3ca4faae9175d048fdd8b4f11508041fa7869e
    repo=$parent_repo
    if [[ $variant == pull ]]; then
        revision=63faf28938a10a44443d905904bd3114b87521dd
        repo=$pr_repo
    fi
    mkdir "$out/tree-$variant"
    cd "$out/tree-$variant"
    git -C "$repo" archive "$revision" | tar -xf -
    if [[ $variant == local ]]; then
        git apply --whitespace=error "$here/../change.diff"
    fi
    mkdir -p crates/polars-plan/examples
    cp "$here/../probe.rs" crates/polars-plan/examples/review_wire.rs
    cargo build --locked -p polars-plan --features serde,is_between --example review_wire
    cp "$CARGO_TARGET_DIR/debug/examples/review_wire" "$out/$variant"
    if [[ $variant != local ]]; then
        git apply --whitespace=error "$here/chunks.diff"
        cargo test --locked -p polars-plan --features serde,is_between --lib > "$out/$variant.log"
        grep -F 'read_legacy_and_binary_dataframe_chunks ... ok' "$out/$variant.log"
        grep '^test result:' "$out/$variant.log"
    fi
done
python3 -B "$here/check.py" --generate "$out/parent" "$out/pull" "$out/local" --file "$out/matrix.json"
cmp "$out/matrix.json" "$here/matrix.json"
