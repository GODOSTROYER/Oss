# Calcite ordering and distribution checks

[The standalone check](OrderTraits.java) creates a Volcano planner with
convention, collation and distribution traits enabled. It requests each
of 96 two-key orders over three columns. Both keys can run in either
direction with nulls first or last. Each request starts with either no
order or one of the 12 single-key orders.

The [two runs](results.log) checked 7,488 sort inputs per build.

| Input | Checks | Expected result |
|---|---:|---|
| Matching prefix | 576 | Both versions reuse the original input. |
| Unrelated order | 6,336 | The original keeps each input. The revision shares the unordered subset for that distribution. |
| Unordered | 576 | Both versions reuse the unordered subset. |

Each immediate input retained its distribution. There were six distinct
unordered subsets for any, singleton, round-robin, hash by field 0,
hash by field 1 and range by fields 2 and 1. The sort requested the
default output distribution throughout. This isolates input sharing.
It does not test planning a new distribution or executing an exchange.

## Replay

Use the [Calcite overlay setup](../README.md#replay). Run from the case
directory after the first replay.

```bash
set -euo pipefail
out="$OUT/replay"
cp=${CALCITE_CP:-$(cat "$out/classpath")}
mkdir "$out/traits"
javac -proc:none -cp "$out/base:$out/planner:$cp" -d "$out/traits" traits/OrderTraits.java
for side in base after
do
  java -ea -Dcalcite.planner.topdown.opt=true -XX:ActiveProcessorCount=1 \
    -XX:TieredStopAtLevel=1 -Xms32m -Xmx256m -cp "$out/traits:$out/$side:$out/planner:$cp" \
    OrderTraits "$side"
done | diff -u traits/results.log -
```
