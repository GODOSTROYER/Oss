#!/bin/bash
# Interleaves variants, one process each, ROUNDS times. Output: JSON lines in $OUT
V=${V:-/home/user/venvs/zarr-4293}; D=$(cd "$(dirname "$0")" && pwd); OUT=${OUT:-$D/results.jsonl}; ROUNDS=${ROUNDS:-5}
: > "$OUT"
r() { "$@" >> "$OUT"; }
for i in $(seq $ROUNDS); do
 for spec in "4000 2000000" "64000 16000000" "1024000 64000000" "16384000 128000000"; do set -- $spec
  for st in memory local; do
   r $V/v3.2.1/bin/python $D/bench.py 3.2.1 v2none $st $1 5 $2
   r $V/v3.5.0/bin/python $D/bench.py main v2none $st $1 5 $2
   r $V/main/bin/python   $D/bench.py optA v2none $st $1 5 $2
   r env FUSED=1 $V/v3.5.0/bin/python $D/bench.py fused v2none $st $1 5 $2
   r $V/v3.5.0/bin/python $D/bench.py main v3none $st $1 5 $2
  done
  r $V/v3.2.1/bin/python $D/bench.py 3.2.1 v2noneF memory $1 5 $2
  r $V/v3.5.0/bin/python $D/bench.py main v2noneF memory $1 5 $2
  r $V/main/bin/python   $D/bench.py optA v2noneF memory $1 5 $2
 done
done
