#!/usr/bin/env bash
# gen.sh <harness> <data dir>   args: path kind rows distinct len codec dict_limit(0=writer default)
set -euo pipefail
h=$1; d=$2; mkdir -p "$d"
for c in none snappy zstd; do
  "$h" gen "$d/s16_50k_$c.parquet"  utf8 1000000 50000 16 $c 0            # ~1.0 MB dictionary: largest the default limit allows
  "$h" gen "$d/s64_100k_$c.parquet" utf8 1000000 100000 64 $c 67108864    # 6.8 MB dictionary
done
"$h" gen "$d/s1k_20k_none.parquet"    utf8 200000 20000 1024 none 67108864  # 20 MB dictionary
"$h" gen "$d/s12_1k_none.parquet"     utf8 1000000 1000 12 none 0           # low cardinality, regression guard
"$h" gen "$d/s16_distinct_none.parquet" utf8 50000 50000 16 none 0          # every value distinct, small strings
