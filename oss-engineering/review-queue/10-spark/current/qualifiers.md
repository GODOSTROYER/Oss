# Repeated columns with different qualifiers

[Trace](qualifiers.csv) · [Scala probe](QualifierChecks.scala) · [Suite outcomes](qualifier-tests.log) · [Checker](check_qualifiers.py)

[AnishMahto’s PR 59655](https://github.com/apache/spark/pull/59655)
counts references by expression ID. It addresses SPARK-60406. The
[SPARK-62350 patch](optimizer.diff) uses those counts to fold an eligible
scalar before duplication. A column and the same column qualified with
`t` share an expression ID. On the selected master revision the count can
miss that second reference. Coordinate these changes before extending
the early fold to mixed qualifiers.

## Measured result

The probe builds a chain of projects, each adding the preceding column
to itself. One input uses the same reference twice. The other qualifies
the second operand at every level. We counted `Add` occurrences immediately
after `CollapseProject` with `alwaysInline=false`. The input, output
attributes, collapsed plan shape and evaluated value were checked.

| Rules on Spark 90c2e97b | Same qualifier, depths 4 / 8 / 10 | Mixed qualifiers, depths 4 / 8 / 10 |
|---|---:|---:|
| Unchanged | 15 / 255 / 1,023 | 15 / 255 / 1,023 |
| PR 59655 production changes | 15 / 255 / 1,023 | 15 / 255 / 1,023 |
| Selected patch | 1 / 1 / 1 | 15 / 255 / 1,023 |
| Both changes | 1 / 1 / 1 | 1 / 1 / 1 |

All 24 plans produced 16, 256 or 1,024 at the respective depths. The
difference concerns intermediate growth. Both rules together passed
399 ScalaTest cases with one ignored in the same 13 suites. The checker
matched each result by suite and test name to the master overlay.

This comparison applies only the two production hunks in `Optimizer.scala`
from [3137a762](https://github.com/apache/spark/tree/3137a762c74a7165e05fd63eb8a13de4230c9000).
It excludes the PR's own suite edits, which share an insertion point with
our tests. No PR 59655 code is included in the selected patch. The combined
suite run used the [master overlay](README.md) and its runtime limitations.
The separate [Maven builds](native.md) used the selected patch alone.

## Repeat the check

For the saved results run `python3 -B check_qualifiers.py` in this folder.
For a new run, finish [the two overlays](README.md) first. Set `REPLAY`
to the directory containing `master-base`, `master-after` and `master/build`.
Use a Spark clone containing the merge base and PR revision below.
The scripts check the original and resulting sources with SHA-256,
compile in a new directory and load each rule from its own class path.

```bash
set -euo pipefail
out=$(mktemp -d)
src=sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst/optimizer/Optimizer.scala
git -C "$SPARK" diff 3cefbf8afca87e2d14f7b69c60a560972a49e3d9 \
    3137a762c74a7165e05fd63eb8a13de4230c9000 -- "$src" > "$out/counts.diff"
export JAVA_TOOL_OPTIONS=-XX:TieredStopAtLevel=1
bash qualifier-merge.sh "$REPLAY" "$out/check" "$out/counts.diff"
bash qual-suites.sh "$REPLAY" "$out/check"
```
