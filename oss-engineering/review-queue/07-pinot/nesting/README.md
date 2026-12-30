# Nested scan accounting

[This additional check](Nesting.java) passes every nonempty candidate
bitmap over ten documents to an AND containing three masked scans. The
masks admit nine, six and three documents, so some children can share
the parent's candidates while others must first evaluate their own mask.

Each bitmap contributes a distinct, nonzero amount to the reported work.
The check compares the returned document IDs and exact value reads with
an integer mask model. It also checks counts on each nested AND and the
parent, verifies that each scan context closes exactly once, and requires
a second attempt to consume the nested AND to fail.

All 4,092 cases passed on each build. The [saved output](results.log)
lists four plans in this order.

| Outer scan order | Middle pair | Cases | Original reads | Revised reads |
|---|---|---:|---:|---:|
| A, B, C | Scan first | 1,023 | 18,414 | 6,117 |
| C, B, A | Scan first | 1,023 | 18,414 | 6,097 |
| A, B, C | Bitmap first | 1,023 | 18,414 | 9,673 |
| C, B, A | Bitmap first | 1,023 | 18,414 | 9,663 |

The fixture constructs the document sets directly, with pushdown and
scan reordering off. It exercises the cardinality guard independently
of the filter factories. It measures neither latency nor live segments.

## Replay

Use JDK 25 and the [class overlay replay](../README.md#replay).
Run from the case directory with `OUT` and the optional `PINOT_CP`
from that setup.

```bash
set -euo pipefail
out="$OUT/run"
cp=${PINOT_CP:-$(cat "$out/classpath")}
mkdir "$out/nesting"
javac -proc:none -cp "$out/base:$cp" -d "$out/nesting" nesting/Nesting.java
for side in base after
do
  java -XX:ActiveProcessorCount=1 -XX:TieredStopAtLevel=1 -Xms32m -Xmx256m \
    -cp "$out/nesting:$out/$side:$cp" Nesting "$side"
done | diff -u nesting/results.log -
```
