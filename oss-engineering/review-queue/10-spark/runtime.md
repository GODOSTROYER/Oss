# Spark runtime check

The [manifest](runtime.json) identifies the 20 Apache Spark JARs used by both Scala overlays, including the Catalyst, core and common-utils test JARs. The group, base version and extension apply to every entry. Each entry records the artifact ID, timestamped version, optional classifier, repository filename and SHA-256. The downloaded JARs matched both the timestamped files and Maven's local SNAPSHOT aliases. All share the timestamp `20261227.012315`. The build number is 70 for `spark-config_2.13` and 113 for the other 19 JARs.

The runtime reports revision `fcd42012e21ab8900261b836f7a247b7b930eb7b` in `spark-version-info.properties` inside `spark-common-utils_2.13`. The two optimizer source files compiled ahead of the runtime and the tests come from the separate source revision `957429001bb47df5b160c3791abd44db3d840f07` with the candidate patch applied on one side. Both overlays run the same candidate tests.

## Check a generated classpath

Use Python 3.10 or newer. Keep `check_runtime.py` beside `runtime.json`. For a replay that uses `bash "$CASE/replay.sh" "$BASE" "$AFTER" "$OUT/replay"`, check the file saved by `build.sh` with the following command.

```bash
python3 -B "$CASE/check_runtime.py" "$OUT/replay/build/classpath"
```

For a resolved classpath supplied in `SPARK_CP`, verify it before starting a build.

```bash
printf '%s\n' "$SPARK_CP" > "$OUT/input-classpath"
python3 -B "$CASE/check_runtime.py" "$OUT/input-classpath"
```

Supply a single line of JAR paths separated by the platform's classpath separator. Use absolute entries for replay because the scripts change directories. The checker resolves relative entries from the classpath file's directory.

The [checker](check_runtime.py) runs offline. It verifies the Spark filenames, all 20 digests and the runtime version and revision. It accepts the exact timestamped names and their matching Maven SNAPSHOT aliases. It rejects extra, duplicate or missing Spark artifacts and competing revision resources. The [recorded checks](runtime-check.log) include the 201-entry classpath, timestamped JARs and seven negative controls.

The other 181 dependencies are outside the hash comparison. Classpath order, compiled overlays and query behavior require separate checks. Maven may resolve newer snapshots. A mismatch means the runtime differs from the recorded run. To reproduce it, use a matching dependency cache and supply the resolved classpath in `SPARK_CP`.
