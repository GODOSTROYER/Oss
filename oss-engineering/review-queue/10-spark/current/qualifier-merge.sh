#!/usr/bin/env bash
# Usage: bash qualifier-merge.sh MASTER_REPLAY OUTPUT_DIRECTORY DIFF_FOR_OPTIMIZER
set -euo pipefail
[[ $# == 3 ]] || exit 2
here=$(cd "$(dirname "$0")" && pwd)
replay=$(realpath "$1")
build="$replay/master/build"
patch=$(realpath "$3")
mkdir "$2"
out=$(realpath "$2")
cp=$(cat "$build/classpath")
src=sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst/optimizer/Optimizer.scala
(
    cd "$replay"
    sha256sum --check <<EOF
09b296788e850f93727d7b95ffc8c74d1796c1393159e77d54b283ecd1392065  master-base/$src
0368c865d6d88f8362d9e2f271588ce7f732d6e30c4bfed7602901dbd93bb643  master-after/$src
EOF
)
cd "$out"
export SPARK_LOCAL_IP=127.0.0.1 SPARK_ANSI_SQL_MODE=true
opts=(-Xmx2g -Xss8m -XX:ActiveProcessorCount=2 -XX:TieredStopAtLevel=1
    "-Djava.io.tmpdir=$out" -Djdk.reflect.useDirectMethodHandle=false)
mkdir classes
java "${opts[@]}" -cp "$cp" scala.tools.nsc.Main -d classes -cp "$cp" "$here/QualifierChecks.scala"
echo "variant,qualifier,depth,adds,value" > results.csv
for side in base after; do
    dir="$out/$side"
    mkdir -p "$dir/$(dirname "$src")" "$dir/classes"
    cp "$replay/master-$side/$src" "$dir/$src"
    ( cd "$dir"
      git apply --no-index --include="$src" "$patch"
      case "$side" in
          base) digest=de760f361dd7bfa237e055786ccf2bc5ced7188b3e461b4d87cf7ce86570e652 ;;
          after) digest=62d738678aadf9c535f8b2965800b3012c0082efa4d97c1250af68da951a4925 ;;
      esac
      printf '%s  %s\n' "$digest" "$src" | sha256sum --check
      java "${opts[@]}" -cp "$cp" scala.tools.nsc.Main -d classes -cp "$build/$side:$cp" "$src"
    )
    for variant in "$side" "$side-59655"; do
        rules="$build/$side"
        if [[ $variant != "$side" ]]; then rules="$dir/classes:$rules"; fi
        java "${opts[@]}" "-Dexpected.classes=${rules%%:*}" -cp "$rules:$out/classes:$cp" \
            org.apache.spark.sql.catalyst.optimizer.QualifierChecks "$variant" | tee -a results.csv
    done
done
