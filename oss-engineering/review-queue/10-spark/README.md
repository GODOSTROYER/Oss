# Spark · bound expression growth during substitution

**Expanded comparison in progress** · Rank 10 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [957429001bb47df5b160c3791abd44db3d840f07](https://github.com/apache/spark/tree/957429001bb47df5b160c3791abd44db3d840f07)

## Draft for discussion

[SPARK-62350](https://issues.apache.org/jira/browse/SPARK-62350) concerns rapid expression growth as optimizer rules copy repeated definitions. This change evaluates a restricted set of repeated scalar expressions before duplicating them during project collapse or inlining a `With` expression. Preserve nullability, inherited metadata and deferred branch errors. Avoid early evaluation for unsupported or impure producers. A failed fold leaves the original expression available at its evaluation site.

The patch includes targeted checks for nested `NULLIF` and `BETWEEN`, null propagation before ANSI division, metadata, conditional errors and impure expressions.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

Both optimizer overlays and the shared checks compiled. The candidate completed **388 tests in 13 suites** with no failures and one ignored test. All eight SPARK-62350 tests ran. The matching baseline and the separate expression and growth comparisons are still in progress.

An earlier implementation could turn a null result into an ANSI exception. The current checks include 84 operand and consumer combinations, 40 expression shapes, 48 additional scalar outcomes and 13 SQL result or error cases. Verify these on the exact rebuilt overlays before review. The diagnostic counts measure expression tree occurrences at a given depth. They do not measure distinct objects, heap size or execution time.

## Owner decision

Complete the paired checks and inspect the remaining growth in aggregate, command and failing-expression cases. DELETE checks use logical plans. Coordinate scope with the [related lambda work](https://github.com/apache/spark/pull/60869). This is a Scala overlay on Spark SQL 5.0.0-SNAPSHOT. A native Spark checkout build is still desirable.

## Replay

Use the [checkout instructions](../README.md#replay), JDK 21, Scala 2.13.18 from the resolved dependencies, Python 3.10+, Maven and loopback access. Read the [runtime notes](runtime.md) before running. Both sides use the same tests and 20 Spark JARs. The Spark runtime revision differs from the optimizer source revision. The [manifest](runtime.json) covers those Spark JARs. The other 181 classpath entries are outside that check. Set `SPARK_CP` to reuse a prepared classpath. Snapshot artifacts can change or expire.

```bash
export JAVA_TOOL_OPTIONS=-XX:TieredStopAtLevel=1
bash "$CASE/replay.sh" "$BASE" "$AFTER" "$OUT/replay"
python3 -B "$CASE/check_runtime.py" "$OUT/replay/build/classpath"
```

The [replay](replay.sh) expects three specific growth tests to fail on the original. All eight modes must return their expected statuses. The separate comparators validate the results and report remaining growth. The two negative-control scripts in the replay deliberately alter recorded logs to check that malformed data is rejected.
