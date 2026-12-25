# pinot-20465 scripts

Everything runs on released pinot 1.6.1 jars plus small source overlays; Pinot itself is not built. Prototypes for
measurement, not a proposed patch. Needs JDK 25 (`$J`), a Pinot clone with tag `release-1.6.1` and commit `959ad281` (`$R`),
and a scratch directory (`$L`).

```sh
# 1. jars (Maven Central rate-limited this machine, so the Google mirror was used through a settings.xml mirror entry)
mvn -B -T 1 -f deps-pom.xml dependency:copy-dependencies -DoutputDirectory=$L/pinotlib -DincludeScope=runtime
# replace RoaringBitmap-1.6.23.jar in $L/pinotlib by 1.7.1, the version master uses; also keep it as $L/lib/RoaringBitmap-1.7.1.jar
# 2. part 4 in isolation
$J/bin/javac -d $L/out -cp $L/lib/RoaringBitmap-1.7.1.jar BitmapBuildBench.java
taskset -c 3 $J/bin/java -Xmx1g -XX:+UseSerialGC -cp $L/out:$L/lib/RoaringBitmap-1.7.1.jar BitmapBuildBench
# 3. overlays and end-to-end single-segment queries
python3 -I make_overlays.py $R $L/ov
for o in p2 p2b p2c p4; do mkdir -p $L/cls/$o; $J/bin/javac -proc:none -nowarn -d $L/cls/$o -cp "$L/pinotlib/*" $L/ov/$o/*.java; done
mkdir -p $L/bench; $J/bin/javac -proc:none -nowarn -d $L/bench -cp "$L/pinotlib/*" SegmentQueryBench.java
./run_segment_bench.sh $J $L <base|p2|p2b|p2c|p4> 1000000 11 0.0001,0.1,0.5 <p2|p2ref|p4>
python3 summarize.py results-segment-p2c.txt
```

Variants: `base` released code; `p2` null test per row, copied from #20464; `p2b` null test through a bitmap iterator;
`p2c` batches drawn from the non-null documents and `andNot` on candidates; `p4` matches collected in an int[] + `addN`.
Times are thread CPU time on a shared, overloaded VM: indicative only. Entries scanned and allocated bytes are the firm evidence.
