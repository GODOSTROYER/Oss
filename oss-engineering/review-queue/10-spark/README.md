# Spark · bound expression growth during substitution

**Paused handoff · rank 10 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip)

Upstream base [957429001bb47df5b160c3791abd44db3d840f07](https://github.com/apache/spark/tree/957429001bb47df5b160c3791abd44db3d840f07).

## Evidence at the pause

**The latest patch has not passed a test run.** The previous version passed 386 tests in 13 suites with one ignored. Three tests failed against the baseline as expected. All 13 SanityCheck lines agreed. However, two of 84 separate boundary queries differed. With ANSI mode enabled, projecting `(1L DIV 0L) + x, x` raised `DIVIDE_BY_ZERO` instead of returning NULLs when x was `CAST(NULL AS BIGINT)` or that cast plus 1.

The saved working patch keeps the original expression when folding produces NULL and adds a regression test. Its patched production classes compiled. The build was interrupted before completion. Files beginning with `10-previous-` in the archive are excerpts from the earlier version.

## Remaining work

Finish compiling the current version and run all modes. Require the 84 CHECK records and 13 result/error records to agree across versions. Confirm test discovery, ANSI and non-ANSI outcomes, untaken branches, metadata propagation and impure expressions. Compare peak expression counts at identical depths, including failure and command cases. Keep the changed behavior visible until that rerun passes.

## Resume

Use the [checkout instructions](../README.md#replay) first. Use JDK 21, Maven and loopback networking. The Scala 2.13.18 overlay used Spark SQL 5.0.0-SNAPSHOT, build `5.0.0-20261227.012315-113`. Snapshots can move. Supply `SPARK_CP` for an existing resolved classpath. The baseline intentionally runs the new tests too. Record nonzero statuses, including expected failures.

```bash
bash "$CASE/build.sh" "$BASE" "$AFTER" "$OUT/build"
for mode in Boundary SanityCheck tests GrowthTrace OtherSites FailingDefs; do
  for side in base after; do
    bash "$CASE/run.sh" "$OUT/build" "$side" "$mode" >"$OUT/$mode-$side.log" 2>&1
    echo "$mode $side exit $?"
  done
done
diff -u <(grep '^CHECK ' "$OUT/Boundary-base.log") <(grep '^CHECK ' "$OUT/Boundary-after.log")
diff -u <(grep '^R ' "$OUT/SanityCheck-base.log") <(grep '^R ' "$OUT/SanityCheck-after.log")
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
