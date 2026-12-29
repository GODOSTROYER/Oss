#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Reuse replay.sh's two rule overlays and its common top-down planner.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo "Usage: bash $0 REPLAY_DIRECTORY NEW_OUTPUT_DIRECTORY" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
replay=$(cd "$1" && pwd)
deps=${CALCITE_CP:-$(cat "$replay/classpath")}
mkdir "$2"
out=$(cd "$2" && pwd)
mkdir "$out/classes" "$out/tmp"
unset JAVA_TOOL_OPTIONS JDK_JAVA_OPTIONS _JAVA_OPTIONS
for type in EnumerableConvention 'EnumerableLimitRule$Config'; do
    file="org/apache/calcite/adapter/enumerable/$type.class"
    if [[ ! -s "$replay/base/$file" || ! -s "$replay/after/$file" ]] ||
            cmp -s "$replay/base/$file" "$replay/after/$file"; then
        echo "Expected distinct base and candidate bytecode for $type" >&2
        exit 1
    fi
done
javac -proc:none -J-Xmx256m -J-XX:+UseSerialGC -J-XX:ActiveProcessorCount=1 \
    -J-XX:TieredStopAtLevel=1 -J-XX:-UsePerfData "-J-Djava.io.tmpdir=$out/tmp" \
    -cp "$replay/base:$replay/planner:$deps" -d "$out/classes" "$here/PopulatedOrderCheck.java"
opts=(-ea -Xmx768m -XX:+UseSerialGC -XX:ActiveProcessorCount=1
      -XX:TieredStopAtLevel=1 -XX:-UsePerfData "-Djava.io.tmpdir=$out/tmp"
      -Duser.language=en -Duser.country=US -Dcalcite.planner.topdown.opt=true
      -Dcalcite.enable.join.commute=true)
names='BAG REQUESTED SQL_KEY PREFIX MIXED FETCH OFFSET PAGE PAST_END MERGE MERGE_PAGE'
for side in base after; do
    cp="$out/classes:$replay/$side:$replay/planner:$deps"
    log="$out/$side.log"
    if ! java "${opts[@]}" -cp "$cp" org.apache.calcite.plan.volcano.PopulatedOrderCheck \
            "$replay" "$side" >"$log" 2>&1; then
        cat "$log" >&2
        exit 1
    fi
    expected=true
    if [[ $side == after ]]; then expected=false; fi
    for tag in PASS TREE MEMO; do
        if [[ $(awk -v tag="$tag" '$1==tag {print $2}' "$log" | paste -sd ' ' -) != "$names" ]]; then
            echo "Missing or unexpected $tag cases in $log" >&2
            exit 1
        fi
    done
    if [[ $(grep -c "^MEMO .* pureSortMatches=$expected$" "$log") != 11 ]]; then
        echo "Unexpected limit-rule matches in $log" >&2
        exit 1
    fi
    sed -n '/^PASS /s/ delivered=.*//p' "$log" >"$out/$side.rows"
    echo "OVERLAY $side"
    grep -E '^(SOURCE|CONTROLS|PASS|TREE|MEMO) ' "$log"
done
diff -u "$out/base.rows" "$out/after.rows"
echo 'All 11 populated query checks passed on both top-down builds.'
