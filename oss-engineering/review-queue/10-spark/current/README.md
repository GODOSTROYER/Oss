# Catalyst on the 30 December source revisions

[Patch](optimizer.diff) · [Shared tests](../build.sh) · [Runtime revision](runtime.json) · [Full classpath](classpath.sha256) · [Saved-result checker](check.py)

The [native Catalyst build](native.md) passed 379 JUnit tests and
399 ScalaTest cases. One case was ignored. The ScalaTest names and
outcomes matched the master overlay below. The
[dependency manifest](native-jars.csv) covers all 222 Maven test dependencies.

Review the two rules in [this patch](optimizer.diff) together. It preserves
the newer `KeepWithInPlace` cleanup in both paths through
`RewriteWithExpression`. The two rules and two modified test files were
identical on the source revisions below before applying the patch.

| Profile and source | Unchanged rules | Patched rules | Records |
|---|---:|---:|---|
| [Runtime commit 5d4e105](https://github.com/apache/spark/tree/5d4e105709ef41199da97c05136dfd7c4579b419) | 395 passed, 3 failed | 398 passed | [Matched](matched.log) |
| [Master 90c2e97](https://github.com/apache/spark/tree/90c2e97b3256b8fa3fe9415e58ba11a33bb2c8bc) | 396 passed, 3 failed | 399 passed | [Master](master.log) |

Each side ran the same 13 ScalaTest suites with all eight SPARK-62350
tests. The three failures before the change cover repeated foldable
columns, nested `NULLIF` and nested `BETWEEN`. The added master test in
`ConstantFoldingSuite` exercises SPARK-62181. Each run ignored the same
window predicate pushdown test. Spark warned about possible timer-thread
leaks in `SimplifyConditionalSuite` on the matched baseline,
`ConvertToLocalRelationSuite` on its candidate and `FoldablePropagationSuite`
on the master candidate. All suites completed. These are local tests.

An independent replay of both profiles with the 201 verified JARs
reproduced the suite counts, the three expected failures per baseline,
185 matched outcomes and 64 growth measurements per comparison.
The [mixed-qualifier experiment](qualifiers.md) tests the interaction
with PR 59655 separately.

## Scope and limits

The two overlays use a shared Spark 5.0.0-SNAPSHOT classpath. For the
matched run, the twenty Spark JARs and the code under test come from
the same revision. The master run also compiled all eight Catalyst
production sources that changed between the two revisions, on **both**
sides. The new class files take precedence over the shared JARs.
See the [build script](../build.sh) for the source list.

The result checks cover 84 boundary outcomes, 40 query shapes, 48 scalar
cases and 13 SQL results or expected errors per side. Separate collapse
checks compare three seeds at three depths. All results matched, including
nulls and deferred ANSI errors. These are expression counts. They cannot
establish improvements in elapsed time or peak memory. Stacked constant
`CASE` fell from 283,987 to 122 peak nodes at depth 8. At depth 12 the
failing `CASE` definition still reached 47,102 and a `DELETE` condition
on a column still reached 20,479. Check whether that restricted scope
suits [SPARK-62350](https://issues.apache.org/jira/browse/SPARK-62350).

## Verify or rebuild

From this directory, run the first two commands offline with Python
3.10+. [The matched archive](matched.zip) and [master archive](master.zip)
contain normalized records from the individual JVMs, including the
test names, process statuses, SQL outputs and growth series. The checker
compares them to their summaries and exercises the two negative-control
suites. Startup text, stack traces, timings and host paths are omitted.

```bash
python3 -B classpath.py
python3 -B check.py
python3 -B test_inputs.py
```

The [eight input checks](test_inputs.py) cover coordinates, missing or
changed dependencies, classpath order, process status, test names and
the collapse diagnostic.

For a new run use Bash, Git, GNU tar, JDK 21, Python 3.10+, curl and
local loopback networking. Keep the review directory inside a full Oss
checkout. Set `SPARK` to a local Spark clone containing both revisions.
Use a fresh temporary directory outside the checkout.

```bash
set -euo pipefail
out=$(mktemp -d)
python3 -B classpath.py --download "$out/jars" > "$out/classpath"
bash replay.sh "$SPARK" "$out/classpath" "$out/both"
```

The download reuses verified files under the supplied cache. It retrieves
timestamped Spark snapshots from Apache and releases from Maven Central.
All 201 files (about 345 MiB) were redownloaded and matched the ordered
SHA-256 manifest on 30 December. Snapshot availability can change.
With an existing cache of timestamped files use `--repository DIR`
instead. Verify a resolved classpath with `--classpath FILE`. Replaying
checks the order, all hashes and the runtime revision, compiles to fresh
directories, and compares both summaries. No JARs are distributed here.

AI assisted with the port, test harness and review notes.
