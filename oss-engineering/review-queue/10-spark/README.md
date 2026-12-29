# Spark · reduce repeated scalar expansion in Catalyst

**Expanded comparison in progress** · Rank 10 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [957429001bb47df5b160c3791abd44db3d840f07](https://github.com/apache/spark/tree/957429001bb47df5b160c3791abd44db3d840f07)

## Draft for discussion

[SPARK-62350](https://issues.apache.org/jira/browse/SPARK-62350) concerns rapid expression growth as optimizer rules copy repeated definitions. This change evaluates a restricted set of repeated scalar expressions before duplicating them during project collapse or at selected `With` inlining sites. Preserve nullability, inherited metadata and deferred branch errors. Avoid early evaluation for unsupported or impure producers. A failed fold leaves the original expression available at its evaluation site.

The patch includes targeted checks for nested `NULLIF` and `BETWEEN`, null propagation before ANSI division, metadata, conditional errors and impure expressions.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

Both optimizer overlays and the shared checks compiled. The candidate completed **388 tests in 13 suites** with no failures and one ignored test. All eight SPARK-62350 tests ran. On the original, 385 passed and three growth tests failed. Both runs ignored one test. The baseline also emitted a possible timer-thread leak warning in `NullExpressionsSuite`. It completed all suites.

An earlier implementation could turn a null result into an ANSI exception. On the rebuilt overlays, all 84 operand and consumer combinations and 40 expression outcomes matched, including the expected errors. All 12 shape counts were smaller. At depth 10 for a producer starting at 100, the project count fell from 5,117 to 82 and the branch count from 5,123 to 88. The aggregate control remained at 6,141. All 48 scalar outcomes matched. Every one of the 20 peak counts was lower. The scalar checker rejected 422 altered logs. All 13 SQL results or errors matched. The extended growth diagnostics are still under test. The diagnostic counts measure expression tree occurrences at a given depth. They do not measure distinct objects, heap size or execution time.

The [project-collapse check](CollapseDiagnostics.scala) uses three seeds for repeated `x + x` projections. At depth 10, the integer case dropped from 1,023 additions to one. The typed null and the cast from Int to Double both retained 1,023 additions on each side. Null propagation removed the former and constant folding removed the latter. Both implementations preserved values and types across all three rules at depths 4, 8 and 10. Expressions outside the early folding rules and general `With` substitutions can still grow exponentially.

## Owner decision

Complete the paired checks and inspect the remaining growth in aggregate, command and failing-expression cases. DELETE checks use logical plans. Coordinate scope with the [related lambda work](https://github.com/apache/spark/pull/60869). This is a Scala overlay on Spark SQL 5.0.0-SNAPSHOT. A native Spark checkout build is still desirable.

## Replay

Use the [checkout instructions](../README.md#replay), JDK 21, Scala 2.13.18 from the resolved dependencies, Python 3.10+, Maven and loopback access. Read the [runtime notes](runtime.md) before running. Both sides use the same tests and 20 Spark JARs. The Spark runtime revision differs from the optimizer source revision. The [manifest](runtime.json) covers those Spark JARs. The other 181 classpath entries are outside that check. Set `SPARK_CP` to reuse a prepared classpath. Snapshot artifacts can change or expire.

```bash
export JAVA_TOOL_OPTIONS=-XX:TieredStopAtLevel=1
bash "$CASE/replay.sh" "$BASE" "$AFTER" "$OUT/replay"
python3 -B "$CASE/check_runtime.py" "$OUT/replay/build/classpath"
bash "$CASE/run-collapse.sh" "$OUT/replay/build" "$OUT/collapse"
```

The [replay](replay.sh) expects three specific growth tests to fail on the original. All eight modes must return their expected statuses. The separate comparators validate the results and report remaining growth. The two negative-control scripts in the replay deliberately alter recorded logs to check that malformed data is rejected.
