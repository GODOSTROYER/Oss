#!/usr/bin/env bash
# Inputs are clean and patched checkouts plus a new output directory.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
harness="$here/../../investigations/calcite-7903/src"
old=$(realpath "$1")
new=$(realpath "$2")
out=$(realpath -m "$3")
mkdir "$out"
if [[ -z "${CALCITE_CP:-}" ]]; then
    mvn -B -f "$here/dependencies.xml" org.apache.maven.plugins:maven-dependency-plugin:3.9.0:build-classpath \
        "-Dmdep.outputFile=$out/classpath"
    CALCITE_CP=$(cat "$out/classpath")
fi
src=core/src/main/java/org/apache/calcite
tests="$new/core/src/test/java/org/apache/calcite"
# Use current planner sources. The Maven dependency supplies unchanged runtime
# classes and generated code so Gradle and a code generator aren't required.
mkdir "$out/planner"
javac -proc:none -cp "$CALCITE_CP" -d "$out/planner" \
    "$old/annotations/src/main/java/org/apache/calcite/annotations/"*.java \
    "$old/$src"/rel/{RelNode,EmptyRowTypePolicy}.java "$old/$src"/plan/volcano/*.java
mapfile -t helpers < <(find "$harness" -name '*.java' | sort)
opts=(-Xmx2750m -XX:ActiveProcessorCount=2 -Dcalcite.planner.topdown.opt=true -Dcalcite.enable.join.commute=true)
for side in base after; do
    root=$old
    if [[ $side == after ]]; then root=$new; fi
    dest="$out/$side"
    mkdir "$dest"
    cp="$dest:$out/planner:$CALCITE_CP"
    javac -proc:none -cp "$cp" -d "$dest" \
        "$root/$src/adapter/enumerable/"{EnumerableConvention,EnumerableLimitRule}.java \
        "${helpers[@]}" "$tests/schemas/HrClusteredSchema.java" "$tests/rel/rules/EnumerableLimitRuleTest.java"
    status=0
    java -ea -cp "$cp" org.junit.platform.console.ConsoleLauncher execute \
        --disable-ansi-colors --select-class org.apache.calcite.rel.rules.EnumerableLimitRuleTest \
        >"$dest/tests.log" 2>&1 || status=$?
    if [[ $side == base ]]; then
        [[ $status == 1 ]]
        grep -Eq '2 tests failed' "$dest/tests.log"
    else
        [[ $status == 0 ]]
        grep -Eq '3 tests successful' "$dest/tests.log"
    fi
    java "${opts[@]}" -cp "$cp" repro.QueryMatrix >"$dest/matrix.log" 2>&1
    java "${opts[@]}" -Dfired=true -cp "$cp" repro.JoinChainStats 4 false 1 >"$dest/chain.log" 2>&1
done
python3 "$here/compare.py" "$out/base" "$out/after"
