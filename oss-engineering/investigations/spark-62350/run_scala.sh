#!/bin/bash
# usage: run_scala.sh JARDIR OUTDIR "SRC1 SRC2" MAINCLASS args...   (compiles against published jars, no Spark build)
set -e
JARS=$1; OUT=$2; SRCS=$3; MAIN=$4; shift 4
SC=${SCALA_JARS:-/home/user/venvs/spark-62350/lib/python3.13/site-packages/pyspark/jars}
mkdir -p "$OUT"
if [ -n "$SRCS" ]; then
  java -Xmx1500m -Xss8m -cp "$SC/*" scala.tools.nsc.Main -nowarn -d "$OUT" -cp "$(ls $JARS/*.jar | tr '\n' ':')$EXTRA_CP" $SRCS
fi
OPENS=$(for p in java.base/{java.lang,java.lang.invoke,java.lang.reflect,java.io,java.net,java.nio,java.util,java.util.concurrent,java.util.concurrent.atomic,sun.nio.ch,sun.nio.cs,sun.security.action,sun.util.calendar} java.base/jdk.internal.ref; do echo -n "--add-opens=$p=ALL-UNNAMED "; done)
exec java -Xmx2g -Xss16m $OPENS -Djdk.reflect.useDirectMethodHandle=false -cp "$OUT:$EXTRA_CP:$(ls $JARS/*.jar | tr '\n' ':')" $MAIN "$@"
