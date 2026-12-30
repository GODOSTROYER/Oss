#!/usr/bin/env bash
# Run this against the pinned Ballista checkout from the parent handoff.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
base=$(cd "${1:?usage: replay.sh BALLISTA_CHECKOUT OUTPUT_DIR}" && pwd)
tree=$(git -C "$base" rev-parse 'HEAD^{tree}')
case "$tree" in
    118d22774aab1a86a8c4429d6b7058b9961cb633) revision=1cbfa362; count=74 ;;
    2b1708bd09462e64f7e41476ad99833f196f2d89) revision=076d1a88; count=79 ;;
    *) echo "Use one of the two Ballista revisions in README.md" >&2; exit 2 ;;
esac
mkdir -p "${2:?provide an output directory}"
out=$(cd "$2" && pwd)
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$out/target}"
[[ "$CARGO_TARGET_DIR" == /* ]] || { echo "Use an absolute target directory" >&2; exit 2; }
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_BUILD_JOBS=1
export RUST_BACKTRACE=0
writer=ballista/core/src/execution_plans/pipelined/writer.rs
tests=execution_plans::pipelined
probe=$tests::writer::queue_probe
mkdir "$out/ordered" "$out/window"
git -C "$base" archive HEAD | tar -x -C "$out/ordered"
cd "$out/ordered"
sha256sum --check - <<EOF
bdc4f749f4e90b5253870a0638c67e5b27a0509fc5ea031fae459dc1a26373f6  $writer
c6e26b389b3538468961cf717eeb274cc0ddf68a904c9e438629953999477320  Cargo.lock
ec88b1301476007c4b531c6dba9b72bd002811aaed175ecf1ade847f49b78365  ballista/core/src/execution_plans/pipelined/tests.rs
b80a5ab2f9f00b8f02abc5c7e8860f1dfb45701daecbb1c01ce7aae03a31e50f  benchmarks/src/bin/shuffle_bench.rs
EOF
git apply --whitespace=error "$here/../change.diff" "$here/probe.diff"
cp -a . "$out/window/"
(cd "$out/window" && git apply --whitespace=error "$here/window.diff")
rustc --version
protoc --version

for variant in ordered window; do
    cd "$out/$variant"
    rustfmt --edition 2024 --check "$writer"
    echo "$variant"
    sha256sum "$writer"
    # The two archived trees can share a target. Force a fresh build of
    # the selected writer even on filesystems with coarse timestamps.
    touch "$writer"
    cargo test --locked -p ballista-core --lib --no-run --message-format=json-render-diagnostics \
        >"$out/$variant.build.jsonl"
    bin=$(python3 - "$out/$variant.build.jsonl" <<'PY'
import json
import sys
with open(sys.argv[1]) as stream:
    candidates = [
        event["executable"]
        for event in map(json.loads, stream)
        if event.get("executable") and event["target"]["name"] == "ballista_core"
    ]
if len(candidates) != 1:
    raise SystemExit(f"expected one ballista_core test executable, got {candidates}")
print(candidates[0])
PY
)
    cd ballista/core
    suite="$out/$variant.suite.log"
    timeout 180 "$bin" "$tests::" --test-threads=1 >"$suite" 2>&1 || {
        cat "$suite" >&2
        exit 1
    }
    grep -Fq 'skewed_hash_exchange_flushes_every_input_after_backpressure ... ok' "$suite"
    grep -Fq 'test result: ok. 28 passed; 0 failed; 2 ignored;' "$suite"
    awk '/^test result: ok\./ {print "suite passed=" $4 " failed=" $6 " ignored=" $8}' "$suite"

    # The sort benchmark enables distinct-count collection by default.
    # Check both staged writers and the HLL tests on the ordered binary.
    if [[ "$variant" == ordered ]]; then
        extra="$out/shuffle.suite.log"
        timeout 600 "$bin" 'hll::tests::' 'execution_plans::shuffle_writer::tests::' \
            'execution_plans::sort_shuffle::writer::tests::' --test-threads=1 > "$extra" 2>&1 || {
                cat "$extra" >&2
                exit 1
            }
        grep -Fq "test result: ok. $count passed; 0 failed; 0 ignored;" "$extra"
        grep -Fq '::column_stats_sketch_the_hash_key_across_inputs ... ok' "$extra"
        if [[ "$revision" == 076d1a88 ]]; then
            for name in int64_hash_compatibility_matches_create_hashes int64_updates_match_reference \
                nullable_int64_updates_match_reference update_shared_scratch_matches_reference \
                column_stats_int64_sketch_matches_reference; do
                grep -Fq "::$name ... ok" "$extra"
            done
        fi
        echo "$revision passed $count HLL and shuffle tests" >&2
    fi

    expected=0
    if [[ "$variant" == window ]]; then expected=4; fi
    cat > "$out/$variant.expected" <<EOF
probe cap=1 held=[0] cancel=false read=12 held_rows=4 peer_rows=$expected
probe cap=1 held=[0] cancel=true read=12 held_rows=4 peer_rows=$expected
probe cap=1 held=[1] cancel=false read=12 held_rows=4 peer_rows=4
probe cap=2 held=[0] cancel=false read=16 held_rows=8 peer_rows=8
probe cap=1 held=[0, 1] cancel=false read=20 held_rows=4 peer_rows=0
EOF
    for run in {1..20}; do
        log="$out/$variant.probe.$run.log"
        timeout 30 "$bin" "$probe::queue_progress" --ignored --exact --nocapture \
            --test-threads=1 > "$log" 2>&1 || { cat "$log" >&2; exit 1; }
        grep -Fq 'test result: ok. 1 passed' "$log"
        sed -n 's/.*\(probe cap=.*\)$/\1/p' "$log" > "$out/$variant.observed"
        diff -u "$out/$variant.expected" "$out/$variant.observed"
    done
    echo "matching observations across 20 runs"
    cat "$out/$variant.observed"

    check="$out/$variant.peer.log"
    rc=0
    timeout 30 "$bin" "$probe::full_first_output_allows_peer_progress" \
        --ignored --exact --nocapture --test-threads=1 > "$check" 2>&1 || rc=$?
    if [[ "$variant" == ordered ]]; then
        [[ "$rc" == 101 ]]
        grep -Fq 'peer stalled behind output zero' "$check"
        grep -Fq 'left: 0' "$check"
        grep -Fq 'right: 4' "$check"
        grep -Fq 'test result: FAILED. 0 passed; 1 failed' "$check"
    else
        [[ "$rc" == 0 ]]
        grep -Fq 'test result: ok. 1 passed' "$check"
    fi
    echo "peer progress assertion exit=$rc"
done
