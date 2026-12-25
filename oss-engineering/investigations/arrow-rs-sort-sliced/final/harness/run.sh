#!/bin/sh
# Builds the harness against the baseline and the candidate worktree, runs the allocation
# binary once per side, then runs the timing binary alternately.
#
# usage: run.sh <baseline worktree> <candidate worktree> <new build dir> <output dir> [rounds]
#
# The build directory must not exist yet, so a stale build can never be reused by mistake.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
base=${1:?baseline worktree}
cand=${2:?candidate worktree}
build=${3:?build dir}
out=${4:?output dir}
rounds=${5:-6}
if [ -e "$build" ]; then
    echo "build dir $build already exists" >&2
    exit 1
fi
mkdir -p "$build" "$out"
for side in base cand; do
    if [ "$side" = base ]; then root=$base; else root=$cand; fi
    mkdir -p "$build/$side"
    cp -r "$here/src" "$build/$side/src"
    sed "s#ARROW_ROOT#$root#" "$here/Cargo.toml" > "$build/$side/Cargo.toml"
    # The pinned toolchain file lives in the worktree, not here
    cp "$root/rust-toolchain.toml" "$build/$side/"
    (cd "$build/$side" && CARGO_TARGET_DIR="$build/target-$side" cargo build -q --release)
    "$build/target-$side/release/alloc" > "$out/alloc-$side.tsv"
done
r=1
while [ "$r" -le "$rounds" ]; do
    if [ $((r % 2)) -eq 1 ]; then order="base cand"; else order="cand base"; fi
    for side in $order; do
        cut -d' ' -f1-3 /proc/loadavg > "$out/timing-$side-$r.load"
        "$build/target-$side/release/timing" > "$out/timing-$side-$r.tsv"
    done
    r=$((r + 1))
done
echo done
