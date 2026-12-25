#!/bin/bash
# usage: run_matrix.sh <dir-with-ism-binaries> <tables-dir> <reps>
for t in append10k append100k one50k churn100k readd100k dv100k append1m; do for m in summary listing scan; do
  [ $t = append1m ] && [ $m != summary ] && continue
  for v in base a1 a2 box a1box; do [ -x $1/ism-$v ] || continue
    for r in $(seq $3); do $1/ism-$v $m $2/$t | sed "s/^/$t $m $v: /"; done
  done; done; done
