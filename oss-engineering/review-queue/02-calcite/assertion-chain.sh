#!/usr/bin/env bash
# Recheck the four-table query using the existing compiled replay. Keep a fresh output directory.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo "Usage: bash $0 REPLAY_DIRECTORY NEW_OUTPUT_DIRECTORY" >&2
    exit 2
fi
replay=$(cd "$1" && pwd)
deps=${CALCITE_CP:-$(cat "$replay/classpath")}
mkdir "$2"
out=$(cd "$2" && pwd)
opts=(-Duser.language=en -Duser.country=US -ea -XX:ActiveProcessorCount=1
      -XX:TieredStopAtLevel=1 -Xmx1024m -XX:+UseSerialGC -XX:-UsePerfData
      "-Djava.io.tmpdir=$out" -Dcalcite.planner.topdown.opt=true
      -Dcalcite.enable.join.commute=true -Dfired=true)
# Require each record, ignore logging noise and remove only the elapsed milliseconds.
records() {
    local file=$1
    if grep -q ' FAIL ' "$file" || [[ $(grep -c '^tables=' "$file") != 1 ]] ||
       ! grep -Eq '^tables=4 noMergeJoin=false commute=true topdown=true round=0 ms=[0-9]+ cost=[^ ]+ ok$' "$file"; then
        return 1
    fi
    local key
    for key in MEMO FIRED COST; do
        [[ $(grep -c "^  $key " "$file") == 1 ]] || return 1
    done
    sed -En '/^tables=/{s/ ms=[0-9]+ / /;p;}; /^  (MEMO|FIRED|COST) /p' "$file"
}
failed=0
for side in base after; do
    root="$replay/$side"
    log="$out/$side.log"
    diagnostic=()
    if [[ ${TRACE_CLASSES:-0} == 1 ]]; then
        diagnostic+=("-Xlog:class+load=info:file=$out/$side.loaded")
    fi
    status=0
    java "${opts[@]}" "${diagnostic[@]}" -cp "$root:$replay/planner:$deps" \
        repro.JoinChainStats 4 false 1 >"$log" 2>&1 || status=$?
    printf '%s\t%d\n' "$side" "$status" >>"$out/status.tsv"
    if [[ $status != 0 ]] || ! records "$log" >"$out/$side.records" ||
       ! records "$root/chain.log" >"$out/$side.expected"; then
        echo "$side failed or has incomplete logs. See $log and $root/chain.log" >&2
        failed=1
    elif ! diff -u "$out/$side.expected" "$out/$side.records"; then
        echo "$side planner records changed under assertions" >&2
        failed=1
    else
        echo "$side four-table flags, cost, memo and rule attempts match with assertions enabled"
    fi
done
exit "$failed"
