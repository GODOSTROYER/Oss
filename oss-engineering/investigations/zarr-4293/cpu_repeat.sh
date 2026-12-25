#!/bin/bash
# Small-chunk focus, more processes: 3.2.1 / main / option A2, v2 no codec, 4000-byte chunks.
V=${V:-/home/user/venvs/zarr-4293}; D=$(cd "$(dirname "$0")" && pwd); OUT=${OUT:-$D/results_a2.jsonl}; : > "$OUT"
for i in $(seq 9); do for st in memory local; do for spec in "4000 2000000" "64000 16000000"; do set -- $spec
 for v in v3.2.1:3.2.1 v3.5.0:main main:optA2; do $V/${v%%:*}/bin/python $D/bench.py ${v##*:} v2none $st $1 7 $2 >> "$OUT"; done
done; done; done
