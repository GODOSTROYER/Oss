#!/usr/bin/env bash
# Usage: bash replay.sh ARROW_REPO NEW_DIR [--profile]
set -euo pipefail
[[ $# == 2 || ( $# == 3 && $3 == --profile ) ]] || exit 2
repo=$(cd "$1" && pwd)
mkdir "$2"
out=$(cd "$2" && pwd)
here=$(cd "$(dirname "$0")" && pwd)
ir="$here/../../22-casts/ir"
main=709214ce90abf4ac21c22e593b3a01e8f7be97d7
pull=eb003485ece4d86c3466ca8c78d35ae87b79927a
export CARGO_TARGET_DIR="$out/target"
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
export CARGO_INCREMENTAL=0 CARGO_PROFILE_RELEASE_DEBUG=0
if [[ $# == 3 ]]; then
    (if [[ -n ${VALGRIND_INCLUDE:-} ]]; then export CPATH="$VALGRIND_INCLUDE"; fi
     cc -O2 -Wall -Werror -c "$ir/request.c" -o "$out/request.o")
fi
for variant in base fixed pr fixed-pr; do
    if [[ $variant == fixed ]]; then
        git apply --whitespace=error "$here/regression.diff" "$here/decode.diff"
    elif [[ $variant == fixed-pr ]]; then
        git apply --whitespace=error "$here/regression.diff" "$here/on-12910.diff"
    else
        ref=$main
        if [[ $variant == pr ]]; then ref=$pull; fi
        mkdir "$out/$variant"
        cd "$out/$variant"
        git -C "$repo" archive "$ref" | tar -xf -
        mkdir -p arrow-cast/examples
        cp "$here/../oracle/oracle.rs" arrow-cast/examples/decoded_rows.rs
    fi
    cargo run --locked --release -p arrow-cast --example decoded_rows -- "$variant" > "$out/$variant.csv"
    cmp "$out/$variant.csv" "$here/../oracle/$variant.csv"
    if [[ $# == 3 && ( $variant == base || $variant == fixed ) ]]; then
        cp "$here/profile.rs" arrow-cast/examples/engine_ir.rs
        cargo rustc --locked --release -p arrow-cast --example engine_ir -- -C "link-arg=$out/request.o"
        cp "$CARGO_TARGET_DIR/release/examples/engine_ir" "$out/$variant-ir"
    fi
done
python3 -B "$here/../oracle/check.py" "$out"
if [[ $# == 3 ]]; then
    bash "$ir/run.sh" "$out/base-ir" "$out/fixed-ir" "$out/profiles"
    python3 -B "$here/counts.py" --profiles "$out/profiles"
fi
