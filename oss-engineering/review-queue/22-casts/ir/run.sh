#!/usr/bin/env bash
# Usage: bash run.sh BASE_BINARY AFTER_BINARY NEW_OUTPUT_DIRECTORY
set -euo pipefail
[[ $# = 3 && -x $1 && -x $2 && ! -e $3 ]] || { echo 'Supply two executables and a fresh output directory' >&2; exit 2; }
mkdir "$3"
export MALLOC_MMAP_THRESHOLD_=131072 MALLOC_ARENA_MAX=1
for run in base-1 after-1 after-2 base-2; do
    case "$run" in base-*) exe="$1";; *) exe="$2";; esac
    dir="$3/$run"
    mkdir "$dir"
    printf '%s %s\n' "$run" "$(sha256sum "$exe" | cut -d' ' -f1)" | tee -a "$3/executables.log"
    valgrind --tool=callgrind --instr-atstart=yes --collect-atstart=no \
        --callgrind-out-file="$dir/cg" --log-file="$dir/valgrind.log" \
        "$exe" > "$dir/probe.log"
    if grep -Fq 'brk segment overflow' "$dir/valgrind.log"; then
        echo "Valgrind heap warning in $run" >&2
        exit 1
    fi
    grep 'Collected' "$dir/valgrind.log"
done
