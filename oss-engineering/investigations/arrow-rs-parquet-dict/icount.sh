#!/usr/bin/env bash
# icount.sh <out dir of build.sh>: instructions per read via callgrind (deterministic).
# (I(11 iterations) - I(1 iteration)) / 10 cancels start-up; the harness always adds one warm-up read.
H=$1; d=$H/data
ic() { valgrind --tool=callgrind --callgrind-out-file=/dev/null "$@" 2>&1 | sed -n 's/.*Collected : //p'; }
for c in "s12_1k_none utf8 all" "s12_1k_none utf8 rand:100" "s16_50k_none utf8 all" "s16_50k_none utf8 rand:2" "s16_50k_zstd utf8 rand:2" "s16_distinct_none utf8 all" "p4k_none binary all"; do
  set -- $c
  for v in "main x" "proto eager" "proto nocopy" "proto lazy" "proto adaptive"; do
    set -- $c $v
    export PDICT=$5
    a=$(ic $H/$4/harness read $d/$1.parquet $2 $3 1 8192); b=$(ic $H/$4/harness read $d/$1.parquet $2 $3 11 8192)
    printf '%-20s %-7s %-9s %-6s %-9s %12d instr/read\n' $1 $2 $3 $4 $5 $(( (b - a) / 10 ))
  done
done
