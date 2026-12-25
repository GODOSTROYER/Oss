#!/bin/sh
# Bytes allocated before (bench worktree) and after (impl-a worktree). Needs a scratch directory.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
scratch=${1:?usage: alloc_compare.sh <scratch dir>}
export CARGO_BUILD_JOBS=2
for w in bench impl-a; do
    mkdir -p "$scratch/$w"
    cp -r "$here/src" "$scratch/$w/"
    sed "s#arrow-rs-wt/impl-a/#arrow-rs-wt/$w/#" "$here/Cargo.toml" > "$scratch/$w/Cargo.toml"
    CARGO_TARGET_DIR="$scratch/target-$w" cargo run -q --release --manifest-path "$scratch/$w/Cargo.toml" --bin alloc > "$scratch/$w.tsv"
done
printf 'case\tbytes before\tbytes after\tallocations before\tallocations after\n'
paste "$scratch/bench.tsv" "$scratch/impl-a.tsv" | awk -F'\t' -v OFS='\t' '{print $1,$2,$5,$3,$6}'
