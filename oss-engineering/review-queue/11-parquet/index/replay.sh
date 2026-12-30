#!/usr/bin/env bash
# Usage: bash replay.sh ARROW_REPOSITORY NEW_DIR [CPU]
set -euo pipefail
[[ $# == 2 || $# == 3 ]] || exit 2
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$1" && pwd)
mkdir "$2"
out=$(cd "$2" && pwd)
cpu=()
if [[ $# == 3 ]]; then cpu=(--cpu "$3"); fi
pin=709214ce90abf4ac21c22e593b3a01e8f7be97d7
mkdir "$out/src"
cd "$out/src"
git -C "$repo" archive "$pin" | tar -xf -
export CARGO_TARGET_DIR="$out/target" CARGO_INCREMENTAL=0
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
file=parquet/src/arrow/decoder/dictionary_index.rs
cp "$here/workload.rs" parquet/examples/scratch_read.rs
cp "$here/../probe.rs" parquet/examples/wide_read.rs
for side in base after; do
    if [[ $side == after ]]; then git apply --whitespace=error "$here/scratch.diff"; fi
    cp "$file" "$out/$side.rs"
    cat "$here/probe.rs" >> "$file"
    cargo test --locked -p parquet --lib arrow::decoder::dictionary_index:: \
        -- --nocapture --test-threads=1 > "$out/$side.log"
    cp "$out/$side.rs" "$file"
    for method in bytes time; do
        args=('--check-cfg=cfg(count_bytes)')
        if [[ $method == bytes ]]; then args+=(--cfg count_bytes); fi
        cargo rustc --locked --release -p parquet --example scratch_read -- "${args[@]}"
        cp "$CARGO_TARGET_DIR/release/examples/scratch_read" "$out/$side-$method"
    done
    cargo build --locked --release -p parquet --example wide_read
    cp "$CARGO_TARGET_DIR/release/examples/wide_read" "$out/$side-wide"
done
if [[ ${CHECK_PR:-0} == 1 ]]; then
    pull=dcc93342b10f6ef22e117f721ae56e17caeab9be
    mkdir "$out/pull"
    cd "$out/pull"
    git -C "$repo" archive "$pull" | tar -xf -
    cmp "$file" "$out/base.rs"
    git apply --whitespace=error "$here/scratch.diff"
    cmp "$file" "$out/after.rs"
    cat "$here/probe.rs" >> "$file"
    cargo test --locked -p parquet --lib arrow::decoder::dictionary_index:: \
        -- --nocapture --test-threads=1 > "$out/pull.log"
    mkdir "$out/pr-results"
    python3 -B "$here/check.py" --directory "$out/pr-results" --matrix-only \
        --collect "$out/base.log" "$out/pull.log"
    cmp "$out/pr-results/matrix.csv" "$here/matrix.csv"
fi
cd "$out"
python3 -B "$here/../../paired.py" bytes-measurements.json ./base-bytes ./after-bytes \
    --rounds 6 "${cpu[@]}"
python3 -B "$here/../../paired.py" time-control-measurements.json ./base-time ./base-time \
    --rounds 6 "${cpu[@]}"
python3 -B "$here/../../paired.py" time-measurements.json ./base-time ./after-time \
    --rounds 12 "${cpu[@]}"
python3 -B "$here/../../paired.py" wide-control-measurements.json ./base-wide ./base-wide \
    --rounds 6 "${cpu[@]}"
python3 -B "$here/../../paired.py" wide-measurements.json ./base-wide ./after-wide \
    --rounds 12 "${cpu[@]}"
python3 -B "$here/check.py" --directory . --collect base.log after.log
cmp matrix.csv "$here/matrix.csv"
