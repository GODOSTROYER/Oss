#!/usr/bin/env bash
# Usage: bash run-collapse.sh REPLAY_BUILD NEW_OUTPUT
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
build=$(realpath "${1:?pass the existing Spark overlay build directory}")
cp=$(cat "$build/classpath")
mkdir "${2:?pass a fresh diagnostic output directory}"
out=$(realpath "$2")
printf 'Logs and diagnostic classes in %s\n' "$out"
mkdir "$out/classes"
cd "$out"
export SPARK_LOCAL_IP=127.0.0.1 SPARK_ANSI_SQL_MODE=true
java_opts=(-Xss8m -Xmx1g -XX:ActiveProcessorCount=1 -XX:TieredStopAtLevel=1
    "-Djava.io.tmpdir=$out" -Djdk.reflect.useDirectMethodHandle=false)
java "${java_opts[@]}" -cp "$cp" scala.tools.nsc.Main -d classes -cp "$cp" \
    "$here/CollapseDiagnostics.scala" 2>&1 | tee compile.log
for pkg in java.base/{java.lang,java.lang.invoke,java.lang.reflect,java.io,java.net,java.nio,java.util,java.util.concurrent,java.util.concurrent.atomic,sun.nio.ch,sun.nio.cs,sun.security.action,sun.util.calendar,jdk.internal.ref}; do
    java_opts+=("--add-opens=$pkg=ALL-UNNAMED")
done
for side in base after; do
    echo "$side   ADDS shape depth postCollapse postNullPropagation postConstantFolding value"
    test -f "$build/$side/org/apache/spark/sql/catalyst/optimizer/CollapseProject.class"
    java "${java_opts[@]}" -cp "$build/$side:$out/classes:$cp" \
        org.apache.spark.sql.catalyst.optimizer.CollapseDiagnostics 2>&1 | tee "$side.log"
done
