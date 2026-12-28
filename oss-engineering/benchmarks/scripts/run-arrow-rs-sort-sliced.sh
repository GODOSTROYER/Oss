#!/bin/sh
# The whole measurement of the arrow-rs sliced list sort change: criterion A/B, bytes and
# instructions per call, timing harness, stand-alone reproducer. Run it on an otherwise idle
# machine. If it is interrupted, run the same command again; finished parts are kept.
#
# usage: run-arrow-rs-sort-sliced.sh <baseline worktree> <candidate worktree> \
#            <harness build dir> <reproducer binary> <results dir>
# See ../../repositories/pins.md for the worktrees and
# ../../pull-requests/arrow-rs-sort-sliced/reproducer/ for the reproducer.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
base=$(realpath "${1:?baseline worktree}")
cand=$(realpath "${2:?candidate worktree}")
build=$(realpath -m "${3:?harness build dir}")
repro=${4:?reproducer binary}
raw=$(realpath -m "${5:?choose a fresh results directory or resume the same run}")
harness=$here/../../investigations/arrow-rs-sort-sliced/final/harness
[ -x "$repro" ] || { echo "missing reproducer binary: $repro" >&2; exit 1; }
case "$raw/" in
    "$(dirname "$here")"/raw-results/*)
        echo "use a results directory outside the archived raw data" >&2
        exit 1 ;;
esac
command -v valgrind >/dev/null || { echo "valgrind is required" >&2; exit 1; }

# Building is not timed
[ -d "$build" ] || sh "$harness/build.sh" "$base" "$cand" "$build"
for side in base cand; do
    if [ "$side" = base ]; then wt=$base; else wt=$cand; fi
    git -C "$wt" diff --exit-code --quiet HEAD -- || { echo "dirty worktree: $wt" >&2; exit 1; }
    if [ "$(cat "$build/$side.commit")" != "$(git -C "$wt" rev-parse HEAD)" ]; then
        echo "$build was not built from $wt as it is now" >&2
        exit 1
    fi
    (cd "$wt" && cargo bench --locked -q -p arrow --features test_utils --bench sort_kernel --no-run)
done

# A resumed run must keep the same standalone program and Arrow source commits.
mkdir -p "$raw"
identity=$(
    printf 'base %s\ncand %s\n' "$(cat "$build/base.commit")" "$(cat "$build/cand.commit")"
    printf 'reproducer %s\n' "$(sha256sum "$repro" | cut -d' ' -f1)"
)
if [ -f "$raw/inputs.txt" ]; then
    [ "$identity" = "$(cat "$raw/inputs.txt")" ] ||
        { echo "different source or reproducer, choose a new results directory" >&2; exit 1; }
elif [ -n "$(ls -A "$raw")" ]; then
    echo "results directory must be empty or contain a matching run" >&2
    exit 1
else
    printf '%s\n' "$identity" > "$raw/inputs.txt"
fi

# Wait for the machine to settle
# High load may be caused by other tenants. Avoid an unbounded wait.
attempts=0
while [ "$(cut -d. -f1 /proc/loadavg)" -ge 1 ] && [ "$attempts" -lt 6 ]; do
    sleep 20
    attempts=$((attempts + 1))
done
cat /proc/loadavg
python3 -u "$here/interleaved.py" --base-dir "$base" --cand-dir "$cand" --bench sort_kernel \
    --filter list --rounds 10 --out "$raw/criterion-list"
sh "$harness/measure.sh" "$build" "$raw/harness" 8
if [ ! -s "$raw/reproducer-arrow-60.2.0.txt" ]; then
    for i in 1 2 3 4 5; do "$repro"; done > "$raw/reproducer.tmp"
    mv "$raw/reproducer.tmp" "$raw/reproducer-arrow-60.2.0.txt"
fi
echo ALL-DONE
