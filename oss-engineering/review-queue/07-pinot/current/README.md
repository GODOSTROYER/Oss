# Pinot · selected revision checks

The [selected revision](https://github.com/apache/pinot/tree/167b8612b13abc55fd8624b611ac7e5ce6fc19ab) and [original review revision](https://github.com/apache/pinot/tree/ae3b30a9dc0403e57ba2055628687b74ad3a6e04) use the same 69 Java input paths in the [overlay replay](../replay.sh). Comparing their bytes found one source difference. `CommonConstants` adds `STATUS_ERROR_CODE`. The three files targeted by [change.diff](../change.diff) match before patching.

## Maven build on 167b861

The Maven wrapper built all 18 projects selected by `-pl pinot-core -am`.
The `pinot-core` module compiled 905 production sources and 583 test sources.
All [99 selected invocations](native-tests.csv) passed in 11 suites. The
eight new test methods account for 11 invocations, including all four
pushdown and argument order combinations. The overlay below ran the same
tests. The two runs provide different dependency checks for one set of cases.

Use a clean patched tree. Follow the [Maven commands](../README.md#replay)
with `./mvnw` in place of `mvn`. We used Maven 3.10.3, Corretto 25.0.5.1,
the fast development profile, one test fork and a 1 GiB test heap.
The build used a local Maven cache with the unchanged ClassLoaderTest
artifacts prefetched. The compiler reported deprecated APIs. This selection
excludes the other test suites and fast development skips style and license checks.

```bash
python3 -B native.py
python3 -B native.py --reports "$AFTER/pinot-core/target/surefire-reports"
```

The [checker](native.py) verifies each suite, test name and outcome in the
CSV. With `--reports` it also requires a matching set of Surefire XML results
from all 11 classes and rejects failures, skips, duplicate names and missing cases.

## Source overlay

* The [recorded output](results.log) shows the same three expected failures when compiling the new tests over the original implementation. The selected patched implementation passed all 99 tests.
* The mixed-scan probe passed 15 cases per build. The nested scan probe passed 4,092 cases per build. The per-plan counts match the earlier [nested scan results](../nesting/results.log) byte for byte.
* The run used JDK 25.0.5.1 and 267 JARs from the existing [overlay classpath](../dependencies.xml). All six Pinot JARs identify [release revision e5a6a40](https://github.com/apache/pinot/tree/e5a6a4036005ff1d6d1d9484051c9b7e6ed4b1d4) in their manifests. They are Pinot 1.6.1. The log records the SHA-256 of the concatenated raw SHA-256 digests of all JARs in classpath order.
* The release classpath contains `lz4-java` 1.12.1. The upstream parent POM changed this dependency from 1.16.0 to 1.17.0 between the two source revisions. This run covers the selected source overlay. The [parent review](../README.md) also records the earlier 17-project reactor and paired timings.

From this directory, `python3 -B check.py` checks the patch hashes against the catalog, the suite totals and the per-plan counts against the [nested scan record](../nesting/results.log).

## Replay

Use the [parent replay](../README.md#replay) with the selected checkout as `BASE` and its patched copy as `AFTER`. Verify the [original 69 inputs](base.sha256) and the [three patch outputs](after.sha256) from this directory.

```bash
set -eo pipefail
evidence=$PWD
(cd "$BASE" && sha256sum --check "$evidence/base.sha256")
(cd "$AFTER" && sha256sum --check "$evidence/after.sha256")
```

The verification used one CPU, a 768 MiB Java heap limit and the replay steps through the mixed-scan checks. It skipped paired timings and then ran the [nested probe](../nesting/README.md#replay) against those newly compiled classes.
