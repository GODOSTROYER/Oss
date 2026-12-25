#!/bin/bash
# Option B prototype: default v3 zstd arrays, codecs always on a thread (main) vs always inline (INLINE_BELOW huge), by chunk size
V=${V:-/home/user/venvs/zarr-4293}; D=$(cd "$(dirname "$0")" && pwd); OUT=${OUT:-$D/results_zstd.jsonl}; : > "$OUT"
for i in 1 2 3 4 5; do for spec in "4000 2000000" "16000 8000000" "64000 16000000" "256000 32000000" "1024000 64000000"; do set -- $spec
 $V/v3.5.0/bin/python $D/bench.py main v3zstd memory $1 3 $2 >> "$OUT"
 INLINE_BELOW=1000000000 $V/v3.5.0/bin/python $D/bench.py inline v3zstd memory $1 3 $2 >> "$OUT"
 FUSED=1 $V/v3.5.0/bin/python $D/bench.py fused v3zstd memory $1 3 $2 >> "$OUT"
done; done
