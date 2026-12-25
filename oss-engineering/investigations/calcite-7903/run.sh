#!/bin/bash
# usage: run.sh <classes dir> <classpath> [-Dprops...] -- tables noMergeJoin rounds
CLS=$1; CP=$2; shift 2; P=(); while [ "$1" != "--" ]; do P+=("$1"); shift; done; shift
exec java -Xmx3g -XX:ActiveProcessorCount=2 -Dcalcite.planner.topdown.opt=${TOPDOWN:-true} -Dcalcite.enable.join.commute=${COMMUTE:-true} "${P[@]}" -cp "$CLS:$CP" repro.JoinChainStats "$@" 2> >(grep -v -E '^Picked up|SLF4J' >&2)
