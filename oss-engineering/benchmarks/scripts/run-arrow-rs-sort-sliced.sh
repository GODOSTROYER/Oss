#!/bin/sh
# The whole measurement of the arrow-rs sliced list sort change: criterion A/B, bytes and
# instructions per call, timing harness, stand-alone reproducer. Run it on an otherwise idle
# machine. If it is interrupted, run the same command again; finished parts are kept.
#
# usage: run-arrow-rs-sort-sliced.sh <baseline worktree> <candidate worktree> \
#            <harness build dir> <reproducer binary>
# See ../../repositories/pins.md for the worktrees and
# ../../pull-requests/arrow-rs-sort-sliced/reproducer/ for the reproducer.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
base=${1:?baseline worktree}
cand=${2:?candidate worktree}
build=${3:?harness build dir}
repro=${4:?reproducer binary}
raw=$here/../raw-results/arrow-rs-sort-sliced
harness=$here/../../investigations/arrow-rs-sort-sliced/final/harness

# Building is not timed
for wt in "$base" "$cand"; do
    (cd "$wt" && cargo bench -q -p arrow --features test_utils --bench sort_kernel --no-run) 2>&1 | tail -2
done
[ -d "$build" ] || sh "$harness/build.sh" "$base" "$cand" "$build"
for side in base cand; do
    if [ "$side" = base ]; then wt=$base; else wt=$cand; fi
    if [ "$(cat "$build/$side.commit")" != "$(git -C "$wt" rev-parse HEAD)" ]; then
        echo "$build was not built from $wt as it is now" >&2
        exit 1
    fi
done

# Wait for the machine to settle
while [ "$(cut -d. -f1 /proc/loadavg)" -ge 1 ]; do sleep 20; done
cat /proc/loadavg
python3 -u "$here/interleaved.py" --base-dir "$base" --cand-dir "$cand" --bench sort_kernel \
    --filter list --rounds 10 --out "$raw/criterion-list"
sh "$harness/measure.sh" "$build" "$raw/harness" 8
if [ ! -s "$raw/reproducer-arrow-60.2.0.txt" ]; then
    for i in 1 2 3 4 5; do "$repro"; done > "$raw/reproducer.tmp" 2>&1
    mv "$raw/reproducer.tmp" "$raw/reproducer-arrow-60.2.0.txt"
fi
echo ALL-DONE
