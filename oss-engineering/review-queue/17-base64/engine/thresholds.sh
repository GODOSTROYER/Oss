#!/usr/bin/env bash
# Run the two binaries produced by replay.sh --profile under two other glibc settings.
set -euo pipefail
[[ $# == 1 ]] || { echo 'Supply the replay output directory' >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
ir="$here/../../22-casts/ir"
out=$(cd "$1" && pwd)
for limit in 65536 262144; do
    dir="$out/profiles-$limit"
    sed "s/MALLOC_MMAP_THRESHOLD_=131072/MALLOC_MMAP_THRESHOLD_=$limit/" \
        "$ir/run.sh" > "$out/run-$limit.sh"
    grep -q "^export MALLOC_MMAP_THRESHOLD_=$limit " "$out/run-$limit.sh"
    bash "$out/run-$limit.sh" "$out/base-ir" "$out/fixed-ir" "$dir"
    cmp "$out/profiles/executables.log" "$dir/executables.log"
    python3 -B "$here/counts.py" --profiles "$dir" > "$out/counts-$limit.csv"
done
