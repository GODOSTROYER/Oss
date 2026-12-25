#!/usr/bin/env bash
# usage: run.sh <path to pipelined_model binary> ; prints every raw line
set -euo pipefail
B=$1
echo "# $(date -u) load: $(cut -d' ' -f1-3 /proc/loadavg)"
echo "## A. deterministic: consumer 0 stalled, how far does the writer get?"
for v in shared fanout local; do for cap in 2 8; do
  $B mode=stall variant=$v cap=$cap inputs=4 outputs=64 batches=400 | grep STALL; done; done
for v in shared fanout; do $B mode=stall variant=$v cap=2 inputs=4 outputs=16 batches=400 | grep STALL; done
echo "## B. unlimited consumers: lock contention upper bound"
for rep in 1 2 3; do
for v in shared local indices fanout; do for o in 16 64 200; do
  $B variant=$v inputs=4 outputs=$o batches=400; done; done; done
echo "## C. contention against writer inputs (shared)"
for rep in 1 2 3; do for i in 1 2 4 8; do $B variant=shared inputs=$i outputs=64 batches=$((1600/i)); done; done
echo "## D. bursty consumers (sleep-dominated)"
for rep in 1 2 3; do for v in shared fanout; do for cap in 2 4 8; do
  $B mode=bursty variant=$v cap=$cap inputs=4 outputs=64 batches=400; done; done; done
