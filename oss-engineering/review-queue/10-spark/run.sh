#!/usr/bin/env bash
# Usage: run.sh OUT {base|after} {tests|Boundary|ShapeChecks|ScalarChecks|SanityCheck|GrowthTrace|OtherSites|FailingDefs}
set -euo pipefail
cd "$1"
out=$PWD
side=$2
mode=$3
[[ $side == after || $side == base ]]
cp=$(cat classpath)
jars="$out/$side:$out/checks:$cp"
export SPARK_LOCAL_IP=127.0.0.1 SPARK_ANSI_SQL_MODE=true
opts=(-Xss16m -Xmx2g -XX:ActiveProcessorCount=2 -Djdk.reflect.useDirectMethodHandle=false
    -Dspark.driver.bindAddress=127.0.0.1 -Dspark.driver.host=127.0.0.1 -Dspark.ui.enabled=false)
for pkg in java.base/{java.lang,java.lang.invoke,java.lang.reflect,java.io,java.net,java.nio,java.util,java.util.concurrent,java.util.concurrent.atomic,sun.nio.ch,sun.nio.cs,sun.security.action,sun.util.calendar,jdk.internal.ref}; do
    opts+=("--add-opens=$pkg=ALL-UNNAMED")
done
mkdir -p "$side-run"
cd "$side-run"
case "$mode" in
    tests)
        args=()
        while read -r suite; do args+=(-s "$suite"); done < "$out/suites"
        java "${opts[@]}" -Dspark.testing=true -cp "$jars" org.scalatest.tools.Runner \
            -oW "${args[@]}"
        ;;
    GrowthTrace|SanityCheck|Boundary|ShapeChecks|ScalarChecks|OtherSites|FailingDefs)
        args=()
        if [[ $mode == GrowthTrace ]]; then args+=(trace); fi
        java "${opts[@]}" -cp "$jars" "org.apache.spark.sql.catalyst.optimizer.$mode" "${args[@]}"
        ;;
    *) echo "Unknown check $mode" >&2; exit 2 ;;
esac
