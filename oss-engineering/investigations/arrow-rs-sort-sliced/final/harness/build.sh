#!/bin/sh
# Builds the harness against the baseline and the candidate worktree.
#
# usage: build.sh <baseline worktree> <candidate worktree> <new build dir>
#
# The build directory must not exist yet, so a stale build can never be reused by mistake.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
base=$(realpath "${1:?baseline worktree}")
cand=$(realpath "${2:?candidate worktree}")
build=$(realpath -m "${3:?build dir}")
for wt in "$base" "$cand"; do
    git -C "$wt" diff --exit-code --quiet HEAD -- || { echo "dirty worktree: $wt" >&2; exit 1; }
done
if [ -e "$build" ]; then
    echo "build dir $build already exists" >&2
    exit 1
fi
if [ "$(git -C "$base" rev-parse HEAD)" = "$(git -C "$cand" rev-parse HEAD)" ]; then
    echo "baseline and candidate must be different commits" >&2
    exit 1
fi
mkdir -p "$build"
for side in base cand; do
    if [ "$side" = base ]; then root=$base; else root=$cand; fi
    mkdir -p "$build/$side"
    cp -r "$here/src" "$here/Cargo.lock" "$root/rust-toolchain.toml" "$build/$side/"
    # Escape checkout names before substituting them into the TOML string.
    python3 - "$here/Cargo.toml" "$root" > "$build/$side/Cargo.toml" <<'PY'
import json, pathlib, sys
print(pathlib.Path(sys.argv[1]).read_text().replace("ARROW_ROOT", json.dumps(sys.argv[2], ensure_ascii=False)[1:-1]), end="")
PY
    (cd "$build/$side" && CARGO_TARGET_DIR="$build/target-$side" cargo build -q --locked --release)
    git -C "$root" rev-parse HEAD > "$build/$side.commit"
done
echo built
