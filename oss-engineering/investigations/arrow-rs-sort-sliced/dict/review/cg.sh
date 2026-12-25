#!/bin/bash
# usage: cg.sh "TYPE N ROWS KEYS ORDER KNULL LIMIT"  -> Ir (millions) for variants 0,1,2 and bytes requested
S=/tmp/claude-0/s/710034618274/scratchpad/review-dict; B=$S/h/target/release/cost
ir=(); al=(); tag=$(echo "$1" | tr ' ' '_')
for v in 0 1 2; do
  x=$(valgrind --tool=callgrind --callgrind-out-file=/dev/null --toggle-collect=measured --cache-sim=no $B $1 $v cg 2>&1 | grep -E "Collected" | sed 's/.*: *//; s/ .*//')
  ir+=($x); al+=($($B $1 $v alloc | cut -d' ' -f1))
done
python3 -c "
import sys
a=list(map(int,sys.argv[2:5]));b=list(map(int,sys.argv[5:8]))
print('| %s | %d | %.2f | %.2f | %d | %d | %d |'%(sys.argv[1],a[0],a[1]/a[0],a[2]/a[0],b[0],b[1],b[2]))" "$1" ${ir[@]} ${al[@]}
