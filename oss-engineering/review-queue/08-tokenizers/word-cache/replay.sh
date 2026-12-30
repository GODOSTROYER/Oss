#!/usr/bin/env bash
# Usage: bash replay.sh TOKENIZERS_REPO NEW_OUTPUT_DIRECTORY
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$1" && pwd)
mkdir "$2"
out=$(cd "$2" && pwd)
main=cf454e3fe7a72d5605b421c119a9ad437417284c
pr=227744f4eb2ba1506c60952197488fda4ca38c6f
cache=tk-encode/src/utils/word_cache.rs
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=1 RUST_TEST_THREADS=1
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_RELEASE_DEBUG=0
export CARGO_PROFILE_RELEASE_LTO=false CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
export CARGO_TARGET_DIR="${REPLAY_TARGET:-$out/target}"
seeds=(8 2927 2929)
unset REQUIRE_BOUND TK_HASH_SEED
rustc -V
cargo -V
# The last hunk adds both regression tests. Apply it alone for the negative controls.
awk '/^@@ / {seen=1; hunk=""} !seen {print} seen {hunk=hunk $0 ORS} END {printf "%s", hunk}' \
    "$case_dir/cache.diff" > "$out/tests.diff"
for variant in main-red pr-red main cache pr both; do
    revision=$main
    case "$variant" in pr*|both) revision=$pr;; esac
    tree="$out/$variant"
    mkdir "$tree"
    git -C "$repo" archive "$revision" | tar -xf - -C "$tree"
    cd "$tree"
    git init -q
    echo "$variant $revision"
    case "$variant" in
        *-red) git apply --whitespace=error "$out/tests.diff";;
        cache|both) git apply --whitespace=error "$case_dir/cache.diff";;
    esac
    cd tokenizers
    # Even when reusing third-party artifacts, force a rebuild for each checkout.
    touch "$cache"
    if [[ $variant == *-red ]]; then
        rc=0
        cargo test --locked -p tk-encode --lib --all-features -- utils::word_cache::tests:: \
            > "$out/$variant.log" 2>&1 || rc=$?
        test "$rc" = 101
        grep -F 'two_spills_that_fit_do_not_reserve_past_the_budget ... FAILED' "$out/$variant.log"
        grep -F 'an_oversized_spill_releases_its_storage_on_eviction ... FAILED' "$out/$variant.log"
        grep -F '21 passed; 2 failed;' "$out/$variant.log"
        test "$(grep -Fc 'assertion failed: cache.spilled_buffer.capacity() <= cache.spilled_budget' "$out/$variant.log")" = 2
        continue
    fi
    cargo test --locked -p tk-encode --lib --all-features > "$out/$variant.log" 2>&1
    grep 'test result:' "$out/$variant.log"
    if [[ $variant == cache ]]; then
        cargo fmt --check -p tk-encode
        cargo test --locked -p tk-encode --lib > "$out/default.log" 2>&1
        cargo test --locked -p tk-encode --lib --no-default-features > "$out/minimal.log" 2>&1
        grep 'test result:' "$out/default.log" "$out/minimal.log"
        cargo clippy --locked -p tk-encode --lib --tests --all-features -- -D warnings
    fi
    mkdir -p examples
    cp "$case_dir/retention.rs" examples/spill_retention.rs
    cargo build --locked --release -p tokenizers --no-default-features --features bpe \
        --example spill_retention > "$out/$variant-build.log" 2>&1
    grep -F "Compiling tk-encode " "$out/$variant-build.log"
    cp "$CARGO_TARGET_DIR/release/examples/spill_retention" "$out/$variant-bin"
    if [[ $variant == main || $variant == cache ]]; then
        # Only add this diagnostic after the uninstrumented crate has been built.
        cat "$case_dir/trace.rs" >> "$cache"
        # Tokenizers randomizes placement per process. Its test-only hook makes the
        # table layout comparable without changing the release binaries.
        for seed in "${seeds[@]}"; do
            echo "$variant TK_HASH_SEED=$seed"
            (
                if [[ $variant == cache ]]; then export REQUIRE_BOUND=1; fi
                export TK_HASH_SEED="$seed" SPILL_TRACE="$out/$variant-$seed.trace"
                cargo test --locked -p tk-encode --lib --no-default-features -- \
                    --exact utils::word_cache::spill_churn_trace --nocapture
            ) > "$out/$variant-$seed-trace.log" 2>&1
            grep -o 'slots=.*' "$out/$variant-$seed-trace.log"
        done
    fi
done
for seed in "${seeds[@]}"; do
    cmp "$out/main-$seed.trace" "$out/cache-$seed.trace"
done
sha256sum "$out"/*.trace "$out"/*-bin
python3 -B "$case_dir/check.py" --collect "$out"
