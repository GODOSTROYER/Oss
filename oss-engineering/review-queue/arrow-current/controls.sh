#!/usr/bin/env bash
# Run after the historical compare.sh has passed on prepare.sh's two checkouts.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
oss="$(realpath "${1:?oss-engineering directory}")"
work="$(realpath "${2:?prepared work directory}")"
out="$(realpath -m "${3:?new results directory}")"
cpu="${4:?allowed CPU number}"
compare="$work/comparison"
harness=investigations/arrow-rs-sort-sliced/final/harness
fuzzer=reviews/arrow-rs-sort-sliced/harness/correctness-fuzzer
build="$work/build"
mkdir "$out"
test "$(git -C "$work/base" rev-parse 'HEAD^{tree}')" = de21e4365008ba7785c8e02265d87490acf6c05c
test "$(git -C "$work/cand" rev-parse 'HEAD^{tree}')" = 2d1a90c2c016fff1219f0f6df032c8c36536802e
test "$(git -C "$work/cand" rev-parse HEAD~2)" = 709214ce90abf4ac21c22e593b3a01e8f7be97d7
(
    cd "$compare"
    cmp base/Cargo.lock cand/Cargo.lock
    cmp base.bin cand.bin
    for side in base cand; do
        cmp "$oss/$fuzzer/src/main.rs" "$side/src/main.rs"
        cmp "$oss/$fuzzer/Cargo.lock" "$side/Cargo.lock"
        grep -x 'arrays 400000, oracle mismatches 0, panics 0, first None' "$side.txt"
    done
    sha256sum base.bin cand.bin
    wc -c base.bin cand.bin
    grep -E '^arrays 20000, oracle mismatches [1-9][0-9]*, panics 0,' negative.txt | cut -d, -f1-3
) > "$out/comparison.txt"
sh "$oss/$harness/build.sh" "$work/base" "$work/cand" "$build"
for side in base cand; do
    root="$build/$side"
    target="$build/target-$side"
    cmp "$oss/$harness/Cargo.lock" "$root/Cargo.lock"
    diff -r "$oss/$harness/src" "$root/src"
    test "$(cat "$build/$side.commit")" = "$(git -C "$work/$side" rev-parse HEAD)"
    cp "$here/limits.rs" "$root/src/bin/"
    (cd "$root" && CARGO_TARGET_DIR="$target" cargo build --locked --release --bin limits)
    cmp "$oss/$harness/Cargo.lock" "$root/Cargo.lock"
    "$target/release/alloc" > "$out/alloc-$side.tsv"
done
(
    cd "$work/base"
    rustc --version
    cargo --version
    git --version
    uname -m
    git rev-parse HEAD^
    for side in base cand; do
        cd "$work/$side"
        git diff --exit-code --quiet HEAD --
        git log -1 --format='%H  %T  %s'
        sha256sum Cargo.lock arrow/benches/sort_kernel.rs arrow-ord/src/sort.rs
    done
    cd "$oss"
    sha256sum implementation/arrow-rs-sort-sliced/list-only/*.diff \
        "$fuzzer"/{Cargo.toml,Cargo.lock,compare.sh,src/main.rs} \
        "$harness"/{Cargo.toml,Cargo.lock,build.sh,src/lib.rs,src/bin/*.rs}
    cd "$here"
    sha256sum prepare.sh controls.sh limits.rs measure.py
) > "$out/inputs.txt"
python3 -B "$here/measure.py" "$out/timings.json" --build "$build" --cpu "$cpu" --rounds 10
(cd "$out" && sha256sum inputs.txt comparison.txt alloc-base.tsv alloc-cand.tsv timings.json > SHA256SUMS)
