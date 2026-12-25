#!/usr/bin/env bash
# adverse.sh <out dir of build.sh>: cases where `adaptive` looked slower in measure.sh, interleaved
H=$1; d=$H/data
for c in "s1k_20k_none rand:10000 9" "s1k_20k_none all 9" "s16_50k_none all 25" "s16_50k_zstd all 15" "s16_50k_zstd rand:100 60" "s12_1k_none all 15" "s16_distinct_none all 80" "s64_100k_zstd all 9"; do
  set -- $c
  for r in 1 2 3 4 5 6 7; do for v in "main x" "proto eager" "proto adaptive" "proto hybrid"; do
    set -- $c $v
    printf '%-14s ' "$4/$5"; PDICT=$5 $H/$4/harness read $d/$1.parquet utf8 $2 $3 8192
  done; done
done
