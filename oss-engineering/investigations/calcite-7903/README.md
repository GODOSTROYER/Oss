# calcite-7903 reproduction

Upstream: apache/calcite `febe25f6ead891eb735466d10a4164e608762980` (2026-12-24), and release 1.42.0. JDK 21.

- `JoinChain.original.java`: the reporter's attachment, unchanged.
- `build_repro.py`: derives `src/repro/JoinChainStats.java` from it (adds memo statistics and rule-firing counts).
- `src/org/apache/calcite/plan/volcano/MemoStats.java`: reads package-private memo state.
- `src/repro/QueryMatrix.java`: 12 queries (sorted inputs, multi-key, outer, aggregate, limit, union) for cost comparison.
- `make_prototype.py`: makes switchable throw-away sources (`-Dp1`, `-Dp3`, `-Dp4`, `-Dp5`).
- `option-A.patch`, `option-B-driver.patch`: the same changes as plain diffs. THROW-AWAY, not for submission.
- `run.sh`: runner. `TOPDOWN` / `COMMUTE` environment variables default to `true`.
- `jfr_top.py`: self/inclusive percentages from a JFR file.
- `mirror.init.gradle`: Google's Maven Central mirror, used because Central returned HTTP 429.

```bash
C=/home/user/upstream/apache__calcite; W=/home/user/upstream/calcite-7903-work
D=/home/user/Oss/oss-engineering/investigations/calcite-7903
# 1. build main
cd $C && ./gradlew -I $D/mirror.init.gradle --no-daemon --max-workers=2 -Dorg.gradle.jvmargs=-Xmx3g :core:jar
# 2. $W/corecls = unzipped core jar; $W/depsmain = dependency jars (mvn dependency:copy-dependencies of
#    calcite-core 1.42.0 minus calcite jars, with avatica replaced by 1.30.0)
CP="$W/corecls:$C/linq4j/build/classes/java/main:$C/annotations/build/classes/java/main:$W/depsmain/*"
javac -d $W/mcls -cp "$CP" $(find $D/src -name '*.java')
# 3. prototypes (needs org.immutables:value on the class path)
python3 $D/make_prototype.py $C $W/psrc && javac -proc:none -d $W/pcls -cp "$CP:value-2.8.8.jar" $W/psrc/*.java
# 4. runs: tables noMergeJoin rounds
$D/run.sh $W/mcls "$CP" -Dfired=true -Dverbose=true -- 4 false 1          # main
$D/run.sh $W/mcls "$W/pcls:$CP" -Dp1=true -Dp3=true -- 4 false 1          # option A
$D/run.sh $W/mcls "$W/pcls:$CP" -Dp1=true -Dp3=true -Dp4=true -- 4 false 1 # options A + B
java -Dcalcite.planner.topdown.opt=true -Dcalcite.enable.join.commute=true -Dp1=true -cp "$W/mcls:$W/pcls:$CP" repro.QueryMatrix
# 5. release 1.42.0: compile src against its jars, then run.sh with that class path
# 6. tests with a patch applied in $C (all pass in the default configuration, 420 run, 6 skipped)
cd $C && ./gradlew :core:test --tests '*TopDown*' --tests 'org.apache.calcite.plan.volcano.*' --tests '*Enumerable*'
# 7. top-down suite: set calcite.planner.topdown.opt=true in core/src/test/resources/saffron.properties
```
