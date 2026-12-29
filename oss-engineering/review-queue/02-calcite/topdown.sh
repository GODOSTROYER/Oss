#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0

# Run after replay.sh. No checkout testkit, Gradle or network is required.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo "Usage: bash $0 REPLAY_DIRECTORY NEW_OUTPUT_DIRECTORY" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
replay=$(cd "$1" && pwd)
out=$2
if [[ -z "${CALCITE_CP:-}" ]]; then
    if [[ ! -s "$replay/classpath" ]]; then
        echo "Set CALCITE_CP to the classpath used by replay.sh." >&2
        exit 2
    fi
    CALCITE_CP=$(cat "$replay/classpath")
fi
for file in planner/org/apache/calcite/plan/volcano/VolcanoPlanner.class \
            {base,after}/org/apache/calcite/adapter/enumerable/{EnumerableConvention,EnumerableLimitRule}.class; do
    if [[ ! -s "$replay/$file" ]]; then
        echo "Missing replay class $replay/$file" >&2
        exit 2
    fi
done
mkdir "$out"
mkdir "$out/classes"
javac -proc:none -J-Xmx384m -J-XX:ActiveProcessorCount=1 -J-XX:TieredStopAtLevel=1 \
    -cp "$replay/base:$replay/planner:$CALCITE_CP" -d "$out/classes" "$here/PlannerOrderCheck.java"
opts=(-ea -Xmx768m -XX:ActiveProcessorCount=1 -XX:TieredStopAtLevel=1
      -Duser.language=en -Duser.country=US
      -Dcalcite.planner.topdown.opt=true -Dcalcite.enable.join.commute=false)
for side in base after; do
    cp="$out/classes:$replay/$side:$replay/planner:$CALCITE_CP"
    log="$out/$side.log"
    if ! java "${opts[@]}" -cp "$cp" org.junit.platform.console.ConsoleLauncher execute \
        --fail-if-no-tests --disable-ansi-colors \
        --select-class org.apache.calcite.plan.volcano.PlannerOrderCheck >"$log" 2>&1; then
        cat "$log" >&2
        exit 1
    fi
    grep '^ORDER ' "$log" | LC_ALL=C sort >"$out/$side.orders"
    if [[ $(cut -d' ' -f2 "$out/$side.orders") != $'ORIGINAL\nREQUESTED\nSQL_ORDER_BY' ]]; then
        echo "Missing or duplicate order checks in $log" >&2
        exit 1
    fi
done
diff -u "$out/base.orders" "$out/after.orders"
echo "All three top-down plans, root orders and both cost triples match."
