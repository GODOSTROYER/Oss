#!/bin/bash
# usage: run_segment_bench.sh <java home> <work dir with pinotlib/ cls/ bench/ segs/> <base|p2|p4> <rows> <rounds> <nullFractions> <p2|p4 query set>
J=$1; L=$2; O=$3; CP="$L/bench:$L/pinotlib/*"; [ "$O" != base ] && CP="$L/cls/$O:$CP"
OPENS="--add-opens=java.base/java.nio=ALL-UNNAMED --add-opens=java.base/sun.nio.ch=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.util=ALL-UNNAMED --add-opens=java.base/java.lang.reflect=ALL-UNNAMED --add-opens=java.base/jdk.internal.misc=ALL-UNNAMED"
exec "$J/bin/java" -Xmx2500m -XX:+UseSerialGC $OPENS -D$O=true -cp "$CP" SegmentQueryBench "$L/segs" "$4" "$5" "$6" "$7" 2>"$L/err.txt"
