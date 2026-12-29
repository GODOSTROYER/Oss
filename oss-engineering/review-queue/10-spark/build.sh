#!/usr/bin/env bash
# Compile both versions of the rules and the same tests with Spark's Scala compiler.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
probes="$here/../../investigations/spark-62350"
base=$(realpath "$1")
after=$(realpath "$2")
out=$(realpath -m "$3")
mkdir "$out"
cd "$out"
if [[ -n ${SPARK_CP:-} ]]; then
    printf '%s\n' "$SPARK_CP" >classpath
else
    mvn -B -f "$here/dependencies.xml" org.apache.maven.plugins:maven-dependency-plugin:3.9.0:build-classpath \
        "-Dmdep.outputFile=$out/classpath"
    SPARK_CP=$(cat classpath)
fi
pkg=org/apache/spark/sql/catalyst
tests="$after/sql/catalyst/src/test/scala/$pkg"
suites=(
    "$tests/optimizer/"{CollapseProject,RewriteWithExpression,ConstantFolding,FoldablePropagation}Suite.scala
    "$tests/optimizer/"{Optimizer,PushFoldableIntoBranches,SimplifyConditional,ColumnPruning,FilterPushdown}Suite.scala
    "$tests/optimizer/"{AggregateOptimize,ConvertToLocalRelation}Suite.scala
    "$tests/expressions/"{ConditionalExpression,NullExpressions}Suite.scala
)
for file in "${suites[@]}"; do
    path=${file#*src/test/scala/}
    path=${path%.scala}
    printf '%s\n' "${path//\//.}"
done >suites
compile() {
    local dest=$1
    shift
    mkdir "$dest"
    java -Xmx2100m -XX:ActiveProcessorCount=2 -Xss8m -cp "$SPARK_CP" scala.tools.nsc.Main \
        -d "$dest" -cp "$SPARK_CP" "$@"
    echo "Compiled $dest"
}
rules=sql/catalyst/src/main/scala/$pkg/optimizer
compile after "$after/$rules/"{Optimizer,RewriteWithExpression}.scala
compile base "$base/$rules/"{Optimizer,RewriteWithExpression}.scala
compile checks "${suites[@]}" "$probes/"{GrowthTrace,SanityCheck,OtherSites,FailingDefs}.scala "$here/Boundary.scala" "$here/ShapeChecks.scala" "$here/ScalarChecks.scala"
