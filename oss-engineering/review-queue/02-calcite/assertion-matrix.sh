#!/usr/bin/env bash
# Run after replay.sh. Takes the compiled replay directory and a fresh output directory.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo "Usage: bash $0 REPLAY_DIRECTORY NEW_OUTPUT_DIRECTORY" >&2
    exit 2
fi
replay=$(cd "$1" && pwd)
out=$2
deps=${CALCITE_CP:-$(cat "$replay/classpath")}
mkdir "$out"
opts=(-Duser.language=en -Duser.country=US -ea -XX:ActiveProcessorCount=1
      -XX:TieredStopAtLevel=1 -Xmx960m -XX:+UseSerialGC -XX:-UsePerfData
      -Dcalcite.planner.topdown.opt=true -Dcalcite.enable.join.commute=true)
for side in base after; do
    root="$replay/$side"
    log="$out/$side.log"
    java "${opts[@]}" -cp "$root:$replay/planner:$deps" repro.QueryMatrix >"$log" 2>&1
    # QueryMatrix catches Throwable and continues, so the process status alone cannot identify a failed plan.
    if grep -q ' FAIL ' "$log" || [[ $(grep -c ' cost=' "$log") != 13 ]]; then
        cat "$log" >&2
        exit 1
    fi
    diff -u <(grep ' cost=' "$root/matrix.log") <(grep ' cost=' "$log")
    echo "$side 13/13 assertion-enabled query reports match the recorded replay"
done
