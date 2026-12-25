#!/bin/sh
# Runs the binaries built by build.sh: bytes requested per call, instructions per call
# (valgrind), then the timing binary, one case at a time, alternating baseline and candidate.
# Run it on an otherwise idle machine. If it is interrupted, run the same command again:
# finished parts and finished timing rounds are kept.
#
# usage: measure.sh <build dir> <output dir> [timing rounds] [calls per instruction count]
set -eu
build=${1:?build dir}
out=${2:?output dir}
rounds=${3:-6}
calls=${4:-50}
mkdir -p "$out"
cp "$build/base.commit" "$build/cand.commit" "$out/"
for side in base cand; do
    "$build/target-$side/release/alloc" > "$out/alloc-$side.tsv"
done

# Instructions per sort_to_indices call = (count with N calls - count with 0 calls) / N
ir() {
    valgrind --tool=cachegrind --cache-sim=no --cachegrind-out-file=/dev/null "$@" 2>&1 |
        awk '/I +refs:/ {gsub(",", "", $NF); print $NF}'
}
if [ ! -e "$out/instructions.done" ]; then
    : > "$out/instructions.tsv"
    for kind in list view; do
        for shape in i64 i64-nullrows i64-nullelems sorted1 bool1; do
            for side in base cand; do
                bin="$build/target-$side/release/count"
                zero=$(ir "$bin" "$kind-$shape" 0)
                many=$(ir "$bin" "$kind-$shape" "$calls")
                echo "$side	$kind-$shape	$(( (many - zero) / calls ))" >> "$out/instructions.tsv"
            done
        done
    done
    # The same for very small arrays, which shows the fixed cost per call
    : > "$out/instructions-tiny.tsv"
    for kind in list view; do
        for rows in 1 8 64; do
            for side in base cand; do
                bin="$build/target-$side/release/count"
                zero=$(ir "$bin" "$kind-i64" 0 "$rows")
                many=$(ir "$bin" "$kind-i64" 1000 "$rows")
                echo "$side	$kind	$rows	$(( (many - zero) / 1000 ))" >> "$out/instructions-tiny.tsv"
            done
        done
    done
    : > "$out/instructions.done"
fi

# One process per case, so that no case inherits the heap or the predictor state of another.
# Baseline and candidate run back to back for each case; the order swaps every round.
"$build/target-base/release/timing" --list > "$out/cases.txt"
r=1
while [ "$r" -le "$rounds" ]; do
    if [ ! -e "$out/timing-round-$r.done" ]; then
        if [ $((r % 2)) -eq 1 ]; then order="base cand"; else order="cand base"; fi
        for side in $order; do
            cut -d' ' -f1-3 /proc/loadavg > "$out/timing-$side-$r.load"
            : > "$out/timing-$side-$r.tsv"
        done
        while IFS= read -r name; do
            for side in $order; do
                "$build/target-$side/release/timing" --exact "$name" >> "$out/timing-$side-$r.tsv"
            done
        done < "$out/cases.txt"
        cat /proc/sys/kernel/random/boot_id > "$out/timing-round-$r.done"
    fi
    r=$((r + 1))
done
echo done
