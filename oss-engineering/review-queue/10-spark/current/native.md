# Catalyst module build

[Selected change](optimizer.diff) · [Dependency manifest](native-jars.csv) · [Test results](native-tests.csv) · [Checker](native.py)

The selected change was applied to
[Apache Spark 90c2e97b](https://github.com/apache/spark/tree/90c2e97b3256b8fa3fe9415e58ba11a33bb2c8bc).
Maven built the Catalyst module and its test sources. The build compiled
823 Scala and 282 Java production sources, followed by 506 Scala and
23 Java test sources. It used the published Spark snapshots for dependencies
outside the module.

| Runner | Suites | Passed | Ignored | Failed |
|---|---:|---:|---:|---:|
| JUnit Platform via Surefire | 18 | 379 | 0 | 0 |
| [Selected ScalaTest suites](native-suites.txt) | 13 | 399 | 1 | 0 |

The ScalaTest results matched the [master overlay](README.md) by suite,
test name and outcome. The ignored case belongs to `FilterPushdownSuite`.
Those same 399 passes appear in both reports. Count them once. The
379 JUnit tests were additional. The run excluded other Catalyst Scala
suites and other Spark modules.

This local check used Maven 3.10.0, Corretto 21.0.13.1, Scala 2.13 on
Linux x86-64 and the UTC time zone. The compiler reported deprecations
and unclaimed annotations. A metadata request to an unrelated repository
failed. The build resolved the recorded dependencies. The Maven format
phase skipped its source checks.

## Second build on a newer revision

[eeea0738](https://github.com/apache/spark/tree/eeea07384d43f1e3c73629634b5fca827cb08b9f)
changed `Optimizer.scala` in the alias and projection rules for `UNION`.
The selected patch applied directly. A fresh offline Catalyst build on
that checkout compiled the same number of production and test sources.
The [checker](native.py) matched all 779 named outcomes above, including
the ignored test, and verified the paths, order and SHA-256 digests for
both classpaths. These results repeat the earlier coverage.

## Dependencies

The CSV records SHA-256 digests and classpath order for the 151 compile
and 222 test dependencies. The test classpath included every compile
artifact. The [201-JAR overlay](classpath.sha256) shared 173 identical
files with this Maven run, including 16 of its 17 Spark dependencies.
The manifest names the timestamped Spark JARs even when Maven loaded
the local `-SNAPSHOT.jar` alias. Maven plugins, JDK files and generated
module classes are outside the dependency manifest.

## Check or repeat the build

Run `python3 -B native.py` here to verify the saved results. Run
`python3 -B test_native.py` to exercise the checker against changed inputs.

For a fresh run, start at the root of a disposable, clean Spark checkout
at either tested revision. Use an absolute path for `HERE` pointing at
this folder. Set `OUT` to an existing directory outside the checkout.
Use an absolute directory for `REPO` containing the Maven cache. The
[settings](native-settings.xml) enable the Apache snapshot repository.
Use an existing matching cache when possible. The `-nsu` flag suppresses
updates to cached snapshots. Without that cache Maven can resolve
different dependencies or fail if a snapshot has expired. Checking
the saved hashes is essential before comparing results. The second
build used offline mode (`-o`) and requires that cache.

```bash
set -euo pipefail
case "$(git rev-parse HEAD)" in
  90c2e97b3256b8fa3fe9415e58ba11a33bb2c8bc) mode=() ;;
  eeea07384d43f1e3c73629634b5fca827cb08b9f) mode=(-o) ;;
  *) echo "Use one of the two tested commits" >&2; exit 1 ;;
esac
test -z "$(git status --porcelain)"
git apply --whitespace=error "$HERE/optimizer.diff"
git diff --check
export SPARK_LOCAL_IP=127.0.0.1 SPARK_ANSI_SQL_MODE=true
export JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=2"
export MAVEN_OPTS="-Xss16m -Xmx4g -XX:ReservedCodeCacheSize=256m"
suites=$(paste -sd, "$HERE/native-suites.txt")
mvn "${mode[@]}" -nsu --no-transfer-progress -B -s "$HERE/native-settings.xml" \
  -Dmaven.repo.local="$REPO" -f sql/catalyst/pom.xml \
  -Dsuites="$suites" -Dspark.test.home="$PWD" test 2>&1 | tee "$OUT/build.log"
python3 -B "$HERE/native.py" --log "$OUT/build.log" --repository "$REPO" \
  --reports "$PWD/sql/catalyst/target/surefire-reports"
```

Passing the build log and dependency cache checks the dependency paths,
order and digests. Passing the report directory checks all 779 named
test outcomes against the saved records. Use `--out "$OUT/results"` for a
new directory of normalized reports. Local XML and full Maven logs can
contain machine-specific data. Only the portable results are included.
