# Calcite · share compatible sort work during join planning

**Native candidate checks pending** · Rank 2 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [190f1ef14c2f22218f84f03a0dedbe9ecf9dd414](https://github.com/apache/calcite/tree/190f1ef14c2f22218f84f03a0dedbe9ecf9dd414)

## Draft for discussion

[CALCITE-7903](https://issues.apache.org/jira/browse/CALCITE-7903) describes a join-planning blowup. For an Enumerable sort over an unrelated input order, the planner can reuse the same input subset with an empty collation and the remaining traits unchanged. This patch retains the input when extending an existing order prefix and when a relation advertises multiple traits. It also prevents the default `EnumerableLimitRule` operand from matching a pure sort without an offset or fetch. The existing guard inside the rule stays in place for custom operands.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

With top-down planning enabled, the native Gradle build passed both selected tests on the original. These exercised `PlannerTest.testThreeWayJoinWithJoinAssociate` and `EnumerableLimitRuleTest.enumerableLimitOnEmptySort`. The candidate's native six-test run is pending.

In a separate Maven classpath replay, the original passed three of five rule tests. It failed the sort-sharing and limit-operand checks. All five passed with the patch. A [three-input control](SharedEnforcerTest.java) registered three sorts on the original and one on the candidate. The physical enforcer stopped matching the limit rule.

The initial patch removed an existing prefix and changed the expected plan and incidental ordering for an unconstrained three-table join. A prefix-only revision threw when a raw input advertised multiple collations. The [revised checks](PlannerOrderCheck.java) cover the original SQL, an explicit required ordering and SQL `ORDER BY`. Each preserved the expected plan, root order `[2]` and both recorded planner cost triples. No wrong query order was established for the discarded patch.

| Four-table join, top-down with commutation | Original | Revised |
|---|---:|---:|
| Logical sets | 137 | 137 |
| Subsets | 2,953 | 2,950 |
| Expressions | 80,812 | 26,363 |
| Enforcers | 59,463 | 5,253 |
| Sorts over ordered inputs | 56,792 | 2,585 |
| Parent links | 85,500 | 30,898 |
| Limit rule attempts | 28,181 | 0 |

All 13 query cases retained their printed costs and logical set counts. Eleven used fewer expressions and two were unchanged. Only `sorted2keySwap` created an extra subset (21 to 22), while its expression count fell from 58 to 43. The four-table cost also matched. The replay checker rejected 216 altered logs, including missing rule counts, inconsistent totals and wrong failure names.

## Owner decision

Review the sort-sharing change separately from the limit-rule match filter. The planner probes use empty scans and measure planner work. They cannot establish equal query output on populated tables or an elapsed-time improvement. Keep the prefix and composite cases when testing different rule sets. See the [original investigation](../../research/dossiers/calcite-7903.md).

## Replay

Use the [checkout instructions](../README.md#replay) first. The [replay](replay.sh) uses Bash, JDK 21, Python 3.10+ and Maven to compile the pinned Volcano planner and relevant rules over Calcite 1.42.0 dependencies. The JUnit cases use assertions. The matrix and join statistics run separately with assertions disabled.

```bash
bash "$CASE/replay.sh" "$BASE" "$AFTER" "$OUT/replay"
bash "$CASE/topdown.sh" "$OUT/replay" "$OUT/order"
python3 "$CASE/negative.py" "$CASE/compare.py" "$OUT/replay"
python3 "$CASE/proof.py" "$CASE" "$OUT/replay" "$OUT/order" "$BASE"
```

For the separate enforcer count, the unpatched control should fail its final assertion. The patched run must exit successfully.

```bash
cp_deps=${CALCITE_CP:-$(cat "$OUT/replay/classpath")}
for side in base after; do
  dest="$OUT/replay/$side"
  classpath="$dest:$OUT/replay/planner:$cp_deps"
  javac -proc:none -cp "$classpath" -d "$dest" "$CASE/SharedEnforcerTest.java"
  rc=0
  java -ea -Dcalcite.planner.topdown.opt=true -Dcalcite.enable.join.commute=true \
    -cp "$classpath" SharedEnforcerTest >"$dest/shared.log" 2>&1 || rc=$?
  if [[ $side == base ]]; then
    [[ $rc == 1 ]] && grep "shared=false memoSorts=3" "$dest/shared.log" || exit 1
  else
    [[ $rc == 0 ]] && grep "shared=true memoSorts=1" "$dest/shared.log" || exit 1
  fi
done
```

For the native Gradle 8.14.8 checks, use the JDKs required by the checkout. The [initialization script](topdown.gradle) forwards the top-down setting to the forked test JVM.

```bash
for tree in "$BASE" "$AFTER"; do
  (cd "$tree" && ./gradlew --no-daemon --max-workers=1 -I "$CASE/topdown.gradle" \
    :core:test --tests org.apache.calcite.tools.PlannerTest.testThreeWayJoinWithJoinAssociate \
    --tests org.apache.calcite.rel.rules.EnumerableLimitRuleTest) || exit 1
done
```
