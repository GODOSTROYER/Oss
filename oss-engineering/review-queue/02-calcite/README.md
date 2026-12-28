# Calcite · share sort enforcers during join planning

**Paused handoff · rank 2 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip)

Upstream base [190f1ef14c2f22218f84f03a0dedbe9ecf9dd414](https://github.com/apache/calcite/tree/190f1ef14c2f22218f84f03a0dedbe9ecf9dd414).

## Evidence at the pause

The JDK 21 native Gradle build and `EnumerableLimitRuleTest` succeeded. In the separate Maven classpath replay, two of three new assertions failed before the patch and all three passed afterwards. The four-table run kept 137 logical sets, reduced expressions from 80,812 to 23,714 and removed 56,792 sorts over ordered inputs. The 13 printed query cost pairs agreed at their recorded precision. Two subset counts grew. The matrix uses empty scans and cannot establish equal query results.

[An independent check](SharedEnforcerTest.java) registered three orders from one set. It found three memo sorts before and one after. Its two logs use assertions. The archive includes a short extract from the native Gradle run.

## Remaining work

Recheck `PlannerTest.testThreeWayJoinWithJoinAssociate` with top-down planning enabled on both native trees. An earlier [investigation](../../research/dossiers/calcite-7903.md) saw a changed expected order. Integrate the three-input assertion if appropriate. Require the correct planner flags, the two expected failure names and a `FIRED` record in [compare.py](compare.py). The recorded limit-rule attempts were 28,181 → 0. The comparator currently accepts missing firing counts.

## Resume

Use the [checkout instructions](../README.md#replay) first. Use Bash 4+, Maven, JDK 21 and Gradle 8.14.8. The replay overlays the pinned classes on Calcite 1.42.0 dependencies. The query and chain probes run separately from the assertion-enabled tests.

```bash
bash "$CASE/replay.sh" "$BASE" "$AFTER" "$OUT/replay"
(cd "$AFTER" && ./gradlew :core:test --tests org.apache.calcite.rel.rules.EnumerableLimitRuleTest)
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
