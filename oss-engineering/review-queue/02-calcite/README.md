# Calcite · share compatible sort work during join planning

**Ready for owner review** · Rank 2 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [190f1ef14c2f22218f84f03a0dedbe9ecf9dd414](https://github.com/apache/calcite/tree/190f1ef14c2f22218f84f03a0dedbe9ecf9dd414)

An [additional planner check](traits/) exercised 7,488 sort inputs
per build across six distributions. All 576 matching prefixes were kept
and all 6,336 unrelated orders shared inputs only within a distribution.

## Draft for discussion

[CALCITE-7903](https://issues.apache.org/jira/browse/CALCITE-7903) describes a join-planning blowup. For an Enumerable sort over an unrelated input order, the planner can reuse the same input subset with an empty collation and the remaining traits unchanged. This patch retains the input when extending an existing order prefix and when a relation advertises multiple traits. It also prevents the default `EnumerableLimitRule` operand from matching a pure sort without an offset or fetch. The existing guard inside the rule stays in place for custom operands.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

Gradle 8.14.8 ran the selected tests with top-down planning enabled. The original passed both tests. The candidate passed **all six**, including `PlannerTest.testThreeWayJoinWithJoinAssociate` and all five `EnumerableLimitRuleTest` cases. The native logs include the executed method names from the XML reports.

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

All 13 query cases retained their cumulative row and CPU estimates at the eight significant digits printed and their logical set counts. Both implementations also ran the matrix with JVM assertions enabled. Each produced the same report byte for byte with and without assertions. Eleven used fewer expressions and two were unchanged. Only `sorted2keySwap` created an extra subset (21 to 22), while its expression count fell from 58 to 43. The four-table cost also matched. The replay checker rejected 216 altered logs, including missing rule counts, inconsistent totals and wrong failure names.

The [populated check](PopulatedOrderCheck.java) executed 11 variants of a three-table join on each top-down build. A separate Java nested loop produced 17 rows, 10 distinct, with 15 rows containing a null. The selected plans agreed with it on multiplicities, required ordering and exact pages. Nine cases chose hash joins. Removing the hash-join rule exercised two merge-join cases, including a seven-row page with mixed null ordering. The check rejected a changed duplicate count and an incorrect null order. In all 11 cases the revised limit-rule operand excluded pure sorts.

## Owner decision

Review the sort-sharing change separately from the limit-rule match filter. Non-collation traits on the relaxed input are kept. No change to the way `EnumerableSort.create` derives its output traits is proposed. The planner matrix uses empty scans. The separate populated queries cover one join shape. Neither measures elapsed-time gains. Keep the prefix and composite cases when testing different rule sets. See the [original investigation](../../research/dossiers/calcite-7903.md).

## Replay

Use the [checkout instructions](../README.md#replay) first. The [replay](replay.sh) uses Bash, JDK 21, Python 3.10+ and Maven to compile the pinned Volcano planner and relevant rules over Calcite 1.42.0 dependencies. The JUnit cases use assertions. The main run collects matrix and join statistics with assertions disabled. The populated, matrix and chain replays shown below enable assertions. The matrix matches byte for byte. The four-table run matches all planner flags, costs, memo counts and rule attempts after excluding elapsed milliseconds.

```bash
bash "$CASE/replay.sh" "$BASE" "$AFTER" "$OUT/replay"
bash "$CASE/populated.sh" "$OUT/replay" "$OUT/populated"
bash "$CASE/assertion-matrix.sh" "$OUT/replay" "$OUT/assertions"
bash "$CASE/assertion-chain.sh" "$OUT/replay" "$OUT/chain-with-assertions"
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

For the native Gradle 8.14.8 checks, use JDK 21 for Gradle and tests with JDK 25 available for compilation. Clear any external planner flags before running. The [initialization script](topdown.gradle) forwards the top-down setting to the forked test JVM.

```bash
for tree in "$BASE" "$AFTER"; do
  (cd "$tree" && ./gradlew --no-daemon --max-workers=1 -I "$CASE/topdown.gradle" \
    :core:test --tests org.apache.calcite.tools.PlannerTest.testThreeWayJoinWithJoinAssociate \
    --tests org.apache.calcite.rel.rules.EnumerableLimitRuleTest) || exit 1
done
```
