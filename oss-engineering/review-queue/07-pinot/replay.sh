#!/usr/bin/env bash
# Compile current filter code and run both controls using a new scratch directory.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
base=$(realpath "$1")
after=$(realpath "$2")
out=$(realpath -m "$3")
mkdir "$out"
cd "$out"
if [[ -z ${PINOT_CP:-} ]]; then
    mvn -B -f "$here/dependencies.xml" org.apache.maven.plugins:maven-dependency-plugin:3.9.0:build-classpath \
        "-Dmdep.outputFile=$out/classpath"
    PINOT_CP=$(cat classpath)
fi
cp=$PINOT_CP
mock=$(tr ':' '\n' <<<"$cp" | grep '/mockito-core-.*jar$')
main=pinot-core/src/main/java/org/apache/pinot/core
tests=pinot-core/src/test/java/org/apache/pinot/core
compile() (
    cd "$1"
    mkdir "$2"
    sources=(
     pinot-segment-local/src/main/java/org/apache/pinot/segment/local/customobject/tdigest/*.java
     pinot-segment-spi/src/main/java/org/apache/pinot/segment/spi/memory/{PinotOutputStream,PrimitiveArrays}.java
     pinot-segment-local/src/main/java/org/apache/pinot/segment/local/utils/ObjectSerDeUtils.java
     "$main/query/aggregation/function/AggregationFunction.java"
     pinot-spi/src/main/java/org/apache/pinot/spi/query/{RemoteAccessStats,QueryExecutionContext}.java
     pinot-spi/src/main/java/org/apache/pinot/spi/utils/CommonConstants.java
     pinot-common/src/main/java/org/apache/pinot/common/utils/RoaringBitmapUnion.java
     pinot-common/src/main/java/org/apache/pinot/common/utils/config/QueryOptionsUtils.java
     pinot-segment-spi/src/main/java/org/apache/pinot/segment/spi/index/reader/{NullValueVectorReader,QueryScopedCache}.java
     "$main/query/request/context/QueryContext.java"
     "$main/operator/filter/"{BaseFilterOperator,BaseColumnFilterOperator,ScanBasedFilterOperator,AndFilterOperator,OrFilterOperator,NotFilterOperator,BitmapBasedFilterOperator,FilterOperatorUtils}.java
     "$tests/operator/filter/"{AndFilterOperatorTest,TestUtils,TestFilterOperator}.java
     pinot-spi/src/main/java/org/apache/pinot/spi/query/QueryThreadContext.java
     pinot-common/src/main/java/org/apache/pinot/common/utils/RoaringBitmapUtils.java
     "$main/common/BlockDocIdIterator.java"
     "$main/common/BlockDocIdSet.java"
     "$main/operator/ProjectionOperatorUtils.java"
     "$main/operator/docidsets/"*.java
     "$main/operator/dociditerators/"*.java
     "$tests/operator/docidsets/"{AndDocIdSetTest,AndDocIdSetPushdownTest,OrDocIdSetTest}.java
     "$tests/operator/dociditerators/"{AndDocIdIteratorTest,BitmapDocIdIteratorTest,DocIdIteratorBatchTest,NotDocIdIteratorTest,OrDocIdIteratorTest,RestrictedScanDocIdIteratorTest,SortedDocIdIteratorTest}.java
    )
    javac -proc:none -cp "$cp" -d "$2" "${sources[@]}"
)
pkg=org.apache.pinot.core.operator
classes=("$pkg.filter.AndFilterOperatorTest")
for c in AndDocIdSetTest AndDocIdSetPushdownTest OrDocIdSetTest;do classes+=("$pkg.docidsets.$c");done
for c in AndDocIdIteratorTest BitmapDocIdIteratorTest DocIdIteratorBatchTest NotDocIdIteratorTest OrDocIdIteratorTest RestrictedScanDocIdIteratorTest SortedDocIdIteratorTest;do classes+=("$pkg.dociditerators.$c");done
list=$(IFS=,;echo "${classes[*]}")

run_tests() {
    java -Dnet.bytebuddy.experimental=true -Xmx1500m -XX:ActiveProcessorCount=2 -Xshare:off "-javaagent:$mock" -cp "$1:$cp" org.testng.TestNG -d "$out/$2" -usedefaultlisteners true -verbose 2 -testclass "$list"
}
compile "$base" "$out/base"
compile "$after" "$out/after"
mkdir red probe
javac -proc:none -cp "base:$cp" -d red "$after/$tests/operator/filter/AndFilterOperatorTest.java"
rc=0
run_tests "red:base" base-results >before.log 2>&1 || rc=$?
cat before.log
[[ $rc == 1 ]]
grep -q 'Total tests run: 99, Passes: 96, Failures: 3, Skips: 0' before.log
grep -Fxq "FAILED: $pkg.filter.AndFilterOperatorTest.testNullableScanWithOnlyNullCandidates" before.log
for order in false true; do
    grep -Fxq "FAILED: $pkg.filter.AndFilterOperatorTest.testNullableScanWithIndex(OFF, $order)" before.log
done
run_tests after after-results | tee after.log
grep -q 'Total tests run: 99, Passes: 99, Failures: 0, Skips: 0' after.log
javac -proc:none -cp "base:$cp" -d probe "$here/Probe.java" "$here/Mixed.java"
for side in base after; do
    java -cp "probe:$side:$cp" Mixed "$side"
done
jvm="java -Xms256m -Xmx512m -XX:+UseSerialGC -XX:ActiveProcessorCount=2 -cp"
python3 "$here/../paired.py" "$out/measurements.json" \
    "$jvm probe:base:$cp Probe base" "$jvm probe:after:$cp Probe after" "${@:4}"
