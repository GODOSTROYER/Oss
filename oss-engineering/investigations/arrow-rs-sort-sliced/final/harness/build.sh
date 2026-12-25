#!/bin/sh
# Builds the harness against the baseline and the candidate worktree.
#
# usage: build.sh <baseline worktree> <candidate worktree> <new build dir>
#
# The build directory must not exist yet, so a stale build can never be reused by mistake.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
base=${1:?baseline worktree}
cand=${2:?candidate worktree}
build=${3:?build dir}
if [ -e "$build" ]; then
    echo "build dir $build already exists" >&2
    exit 1
fi
mkdir -p "$build"
for side in base cand; do
    if [ "$side" = base ]; then root=$base; else root=$cand; fi
    mkdir -p "$build/$side"
    cp -r "$here/src" "$build/$side/src"
    sed "s#ARROW_ROOT#$root#" "$here/Cargo.toml" > "$build/$side/Cargo.toml"
    # The pinned toolchain file lives in the worktree, not here
    cp "$root/rust-toolchain.toml" "$build/$side/"
    (cd "$build/$side" && CARGO_TARGET_DIR="$build/target-$side" cargo build -q --release)
    git -C "$root" rev-parse HEAD > "$build/$side.commit"
done
echo built
