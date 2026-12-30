# Pinot · selected revision checks

The [selected revision](https://github.com/apache/pinot/tree/167b8612b13abc55fd8624b611ac7e5ce6fc19ab) and [original review revision](https://github.com/apache/pinot/tree/ae3b30a9dc0403e57ba2055628687b74ad3a6e04) use the same 69 Java input paths in the [overlay replay](../replay.sh). Comparing their bytes found one source difference. `CommonConstants` adds `STATUS_ERROR_CODE`. The three files targeted by [change.diff](../change.diff) match before patching.

## Results

* The [recorded output](results.log) shows the same three expected failures when compiling the new tests over the original implementation. The selected patched implementation passed all 99 tests.
* The mixed-scan probe passed 15 cases per build. The nested scan probe passed 4,092 cases per build. The per-plan counts match the earlier [nested scan results](../nesting/results.log) byte for byte.
* The run used JDK 25.0.5.1 and 267 JARs from the existing [overlay classpath](../dependencies.xml). All six Pinot JARs identify [release revision e5a6a40](https://github.com/apache/pinot/tree/e5a6a4036005ff1d6d1d9484051c9b7e6ed4b1d4) in their manifests. They are Pinot 1.6.1. The log records the SHA-256 of the concatenated raw SHA-256 digests of all JARs in classpath order.
* The release classpath contains `lz4-java` 1.12.1. The upstream parent POM changed this dependency from 1.16.0 to 1.17.0 between the two source revisions. This run covers the selected source overlay. The native Maven reactor and paired timing results in the [parent review](../README.md) belong to the earlier pin.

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
