#!/usr/bin/env bash
# measure.sh <out dir of build.sh>   main vs. prototype variants; see README.md
H=$1; d=$H/data
row() { # file type selection iters batch
  echo -n "main      "; "$H/main/harness" read "$d/$1" $2 $3 $4 $5
  for m in eager nocopy lazy adaptive; do
    [[ $2 == *view ]] && continue
    [[ $2 == binary && ( $m == nocopy || $m == adaptive ) ]] && continue
    printf '%-10s' $m; PDICT=$m "$H/proto/harness" read "$d/$1" $2 $3 $4 $5
  done
}
echo "## sparse reads"
for f in s16_50k_none s16_50k_snappy s16_50k_zstd s64_100k_none s64_100k_zstd s1k_20k_none; do
  for k in rand:2 rand:100 rand:10000 all; do
    n=200; [[ $k == all ]] && n=40
    row $f.parquet utf8 $k $n 8192
    [[ $k == rand:2 ]] && row $f.parquet utf8view $k $n 8192
  done
done
echo "## regression guards"
row s12_1k_none.parquet utf8 all 60 8192
row s12_1k_none.parquet utf8 rand:100 200 8192
row s16_distinct_none.parquet utf8 all 200 8192
