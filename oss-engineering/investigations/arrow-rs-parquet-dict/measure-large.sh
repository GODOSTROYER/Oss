#!/usr/bin/env bash
# measure-large.sh <out dir of build.sh> <python with pyarrow>: distinct large binaries, #10694
H=$1; py=$2; d=$H/data; here=$(dirname "$0")
for f in p256k_none p256k_snappy p64k_none p4k_none; do
  for pool in mimalloc system; do ARROW_DEFAULT_MEMORY_POOL=$pool $py -I $here/read_pyarrow.py $d/$f.parquet 9; done
  for b in 1024 64; do
    echo "batch=$b"
    echo -n "main           "; $H/main/harness read $d/$f.parquet binary all 9 $b
    for m in "eager 1" "lazy 0" "lazy 1"; do set -- $m
      printf '%-7s res=%s  ' $1 $2; PDICT=$1 PRESERVE=$2 $H/proto/harness read $d/$f.parquet binary all 9 $b
    done
  done
  echo -n "main/view      "; $H/main/harness read $d/$f.parquet binaryview all 9 1024
done
