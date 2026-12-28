#!/bin/sh
# Build the existing oracle against two Arrow checkouts and compare every index.
# Usage: sh compare.sh <baseline> <candidate> <new build directory> [cases]
set -eu
here=$(cd "$(dirname "$0")" && pwd)
base=$(realpath "${1:?baseline}")
cand=$(realpath "${2:?candidate}")
out=$(realpath -m "${3:?new build directory}")
cases=${4:-400000}
[ "$cases" -gt 0 ]
if [ "$(git -C "$base" rev-parse HEAD)" = "$(git -C "$cand" rev-parse HEAD)" ]; then
    echo "baseline and candidate must be different commits" >&2
    exit 1
fi
mkdir "$out"
for side in base cand; do
    if [ "$side" = base ]; then tree=$base; else tree=$cand; fi
    git -C "$tree" diff --exit-code --quiet HEAD --
    git -C "$tree" rev-parse HEAD
    mkdir "$out/$side"
    cp -r "$here/src" "$here/Cargo.lock" "$tree/rust-toolchain.toml" "$out/$side/"
    python3 - "$here/Cargo.toml" "$tree" > "$out/$side/Cargo.toml" <<'PY'
import json, pathlib, sys
print(pathlib.Path(sys.argv[1]).read_text().replace("ARROW_ROOT", json.dumps(sys.argv[2], ensure_ascii=False)[1:-1]), end="")
PY
    (cd "$out/$side" && cargo build -q --locked --release --target-dir "$out/$side/target")
    bin="$out/$side/target/release/difft"
    "$bin" count "$cases" "$out/$side.bin" > "$out/$side.txt"
    cat "$out/$side.txt"
    grep -q "^arrays $cases, oracle mismatches 0, panics 0, first None$" "$out/$side.txt"
    test -s "$out/$side.bin"
done
cmp "$out/base/Cargo.lock" "$out/cand/Cargo.lock"
cmp "$out/base.bin" "$out/cand.bin"
sha256sum "$out/base.bin" "$out/cand.bin"
# A comparison with deliberately wrong sort options must fail.
"$bin" neg 20000 > "$out/negative.txt"
grep -Eq '^arrays 20000, oracle mismatches [1-9][0-9]*, panics 0,' "$out/negative.txt"
cut -d, -f1-3 "$out/negative.txt"
