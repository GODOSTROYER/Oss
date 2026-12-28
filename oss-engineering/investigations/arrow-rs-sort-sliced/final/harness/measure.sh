#!/bin/sh
# Runs the binaries built by build.sh: bytes requested per call, instructions per call
# (valgrind), then the timing binary, one case at a time, alternating baseline and candidate.
# Run it on an otherwise idle machine. If it is interrupted, run the same command again:
# finished parts and finished timing rounds are kept.
#
# usage: measure.sh <build dir> <output dir> [timing rounds] [calls per instruction count] [timing regex]
# The timing regex selects whole cases by name. Allocation and instruction counts always run in full.
set -eu
build=${1:?build dir}
out=${2:?output dir}
rounds=${3:-6}
calls=${4:-50}
filter=${5:-.*}
[ "$rounds" -ge 0 ] && [ "$calls" -gt 0 ] || { echo "invalid rounds or calls" >&2; exit 1; }
mkdir -p "$out"
# A rebuild with the same source can change the instruction and timing results.
# Refuse to combine different binaries or call counts in a resumed measurement.
identity=$(
    printf 'calls %s\nfilter %s\n' "$calls" "$filter"
    cd "$build"
    sha256sum base.commit cand.commit target-base/release/alloc target-cand/release/alloc \
        target-base/release/count target-cand/release/count target-base/release/timing target-cand/release/timing
)
if [ -e "$out/inputs.txt" ]; then
    if [ "$identity" != "$(cat "$out/inputs.txt")" ]; then
        echo "the build or call count has changed, use a fresh output directory" >&2
        exit 1
    fi
elif [ -n "$(ls -A "$out")" ]; then
    echo "refusing to overwrite data without a matching inputs.txt" >&2
    exit 1
else
    printf '%s\n' "$identity" > "$out/inputs.txt"
fi
for side in base cand; do
    cp "$build/$side.commit" "$out/"
    if [ ! -s "$out/alloc-$side.tsv" ]; then
        "$build/target-$side/release/alloc" > "$out/alloc-$side.tmp"
        mv "$out/alloc-$side.tmp" "$out/alloc-$side.tsv"
    fi
done

# Instructions per sort_to_indices call = (count with N calls - count with 0 calls) / N
ir() {
    log=$(valgrind --tool=cachegrind --cache-sim=no --cachegrind-out-file=/dev/null "$@" 2>&1) ||
        { echo "$log" >&2; exit 1; }
    printf '%s\n' "$log" | awk '/I +refs:/ {gsub(",", "", $NF); count=$NF}
        END {if (count !~ /^[0-9]+$/ || count == 0) exit 1; print count}'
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
"$build/target-base/release/timing" --list > "$out/cases.tmp"
grep -E -- "$filter" "$out/cases.tmp" > "$out/cases.txt" ||
    { echo "no timing cases match $filter" >&2; exit 1; }
mv "$out/cases.tmp" "$out/all-cases.txt"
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
