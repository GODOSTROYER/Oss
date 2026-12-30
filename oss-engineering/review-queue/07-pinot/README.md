# Apply a selective bitmap before a nullable single-value scan

[Pinot issue 20465](https://github.com/apache/pinot/issues/20465) ·
[Research](../../research/dossiers/pinot-20465.md) ·
[Patch](change.diff) · [Measurements](measurements.json) · [Test records](checks.zip)

**Ready for owner review** · Rank 7 · [All contributions](../HANDOFF.md)

Reviewed against [ae3b30a9dc0403e57ba2055628687b74ad3a6e04](https://github.com/apache/pinot/tree/ae3b30a9dc0403e57ba2055628687b74ad3a6e04).

The [selected revision rerun](current/) used Pinot source at `167b861`
and the project's Maven wrapper. All 18 selected projects built and
all 99 test invocations passed. The overlay with released dependencies
also passed the 99 invocations, 15 mixed cases and 4,092 nested cases. The counts below come
from the original build.

[PR 20464](https://github.com/apache/pinot/pull/20464) already covers
dictionary expressions. Pushdown modes also exist in
[19408](https://github.com/apache/pinot/pull/19408) and
[19589](https://github.com/apache/pinot/pull/19589).
The remaining case is a plain nullable single-value scan with pushdown
disabled. This covers only part of the open issue.

**Owner decision.** Discuss the scope of part 2 first. The proposal changes how
the default AND path combines a specific pair of filters. It leaves the
multi-value expression work in [PR 20407](https://github.com/apache/pinot/pull/20407)
alone. Ask whether this optimization belongs here or in the existing
restriction pushdown modes.

## Change and limits

A nullable scan can appear as an AND of a scan and a non-null bitmap.
With pushdown off in both levels, the inner AND can read every non-null
value even if a sibling bitmap admits very few rows. The patch gives the
outer iterator the scan and mask directly, letting it intersect the bitmaps
first. It keeps the scan's counters visible on the consumed child. An empty
intersection now closes the scan even when it reads no values.

The rewrite requires a direct sibling bitmap strictly smaller than the mask,
and exactly a single-value scan followed by a bitmap in the nested AND.
All direct children of the outer AND must be bitmaps or nested ANDs.
This keeps an existing direct scan from running ahead of a nested scan
that would have reduced its input.
That structural test also matches masks unrelated to null handling. Comparing
cardinalities is a heuristic. It cannot predict intersection size or the
cost of materializing intermediate bitmaps. Review its cost for other
distributions and the change to empty-input cleanup independently.

## Checks and measurements

A [nested AND check](nesting/) matched document IDs, per-child scan
accounting and resource cleanup in 4,092 cases per build. Three masked
scans read 31,550 values across the fixtures, down from 73,656.

Pinot's Maven build completed all 17 modules selected by `-pl pinot-core -am`.
The 11 suites passed all **99 invocations** across 80 test methods. The
standalone classpath run exercised the same 99 invocations. Count them once.

With the original production classes, 96 invocations passed. Both child
orders with pushdown off read eight values where the test expected five.
The third failure read values when the bitmap admitted only null rows.
The test class and its nullable scan fixture had identical bytecode on
both sides.

[A separate control](Mixed.java) checked the returned rows, exact value IDs,
scan statistics and context cleanup on 15 ten-document cases per version.
The [earlier patch](https://github.com/GODOSTROYER/Oss/blob/23ca3cfe6e0d8d1af36ca8b28df33fe66dbde6cc/oss-engineering/review-queue/07-pinot/change.diff)
could increase the work when an unmasked scan preceded a masked one.
With eight candidates it fetched 16 values to return row 7. The original
and revised plans both fetched 10. With one candidate the new guard also
forgoes a possible reduction from 10 to two in the mixed case. For one
or two masked scans it retained the reductions from nine to one and 18 to
two. These checks are separate from the 99 TestNG invocations. See
`07-mixed.log`.

[The probe](Probe.java) drives the real filter operators over 262,161
in-memory INT values per column. Across 15 shapes it checks each returned
document ID against an independent expectation, compares scan statistics
with the count of INT values fetched across batches and verifies that all
reader contexts closed. Index cases use a prebuilt non-nullable bitmap.
An index that handles nulls in a second AND may miss this rewrite. Each
JVM rotates the cases for 16 warm-up rounds and 15 measured rounds.
The table reports reads and median per-thread allocation, plus the median
paired ratio of thread CPU time across six pairs.

| Case | Output rows | Reads before → after | Bytes before → after | CPU ratio |
|---|---:|---:|---:|---:|
| 1% index, 10% nulls | 1,180 | 235,721 → 2,353 | 230,920 → 53,752 | 0.044 |
| Two scans, 1% index | 528 | 471,705 → 3,170 | 455,320 → 96,400 | 0.071 |
| 50% index, 10% nulls | 58,681 | 235,721 → 117,724 | 258,680 → 258,424 | 0.506 |
| 99.99% index, rare matches | 2,361 | 235,721 → 235,721 | 63,832 → 63,832 | 0.999 |
| Streaming, first 10 | 10 | 256 → 256 | 83,632 → 83,632 | 0.956 |

The first row's CPU ratios ranged from 0.030 to 0.067. The dense rare-match
case ranged from 0.772 to 1.655 and streaming from 0.833 to 1.096. Neither
control establishes a timing gain. With the 50% index, CPU ratios ranged
from 0.339 to 1.616. Even with unchanged read counts, two scans without an
index ranged from 0.553 to 1.803. The CPU samples overlapped other builds.
An exploratory run of the earlier unconditional rewrite increased
allocation for the dense rare-match case. This motivated the cardinality guard.
Standalone scans, the nested OR, eager pushdown and disabled null handling
retained their read counts. Recheck with JMH and real
segment layouts before extrapolating to query latency.

## Replay

Prepare both trees with the [queue instructions](../README.md#replay).
Use a JDK 25 HotSpot VM with thread CPU and allocation counters, Maven 3.9
and Python. We used Corretto 25.0.5.1 and the Maven 3.9.11 CLI. The pinned
wrapper selects Maven 3.10.3. The `pinot-fastdev` profile skips style and
license checks. The proxy required prefetching the five unchanged ClassLoaderTest
fixtures from `pinot-spi/pom.xml` with `dependency:resolve` and strict checksums.
The native run selects the modules needed by `pinot-core`.
It does not build the entire distribution or start a Pinot server.

```bash
export JAVA_TOOL_OPTIONS=-XX:ActiveProcessorCount=2
(
  cd "$AFTER" || exit 1
  classes=AndFilterOperatorTest,AndDocIdSetTest,AndDocIdSetPushdownTest,OrDocIdSetTest
  classes+=,AndDocIdIteratorTest,BitmapDocIdIteratorTest,DocIdIteratorBatchTest
  classes+=,NotDocIdIteratorTest,OrDocIdIteratorTest,RestrictedScanDocIdIteratorTest,SortedDocIdIteratorTest
  mvn -B -ntp -T 1 -Ppinot-fastdev -pl pinot-core -am \
    -Dunit.test.fork.count=1 -Dunit.test.fork.heap=1024m \
    -Dsurefire.failIfNoSpecifiedTests=false -Dtest="$classes" test
)
```

For the native control, copy only the changed `AndFilterOperatorTest.java`
to a disposable copy of the original checkout and repeat the command there. Expect the
three failures described above. The local control reused the completed
build in a copy, removed the changed class files and old reports, then
recompiled the two original sources and the test with
`-o -Dmaven.compiler.useIncrementalCompilation=false`.

The separate replay compiles the pinned document sets, iterators,
relevant filters, supporting sources and targeted tests with `javac`.
[The classpath](dependencies.xml) supplies the remaining Pinot 1.6.1
dependencies, RoaringBitmap 1.7.2, TestNG 7.12 and Mockito 5.25. This is a
source overlay. It does not cover the full Maven reactor or server.

```bash
export JAVA_TOOL_OPTIONS=-XX:ActiveProcessorCount=2
bash "$CASE/replay.sh" "$BASE" "$AFTER" "$OUT/run" --cpu 3
```

The script checks the expected failures first, then the patched
suite, both sides of the mixed-scan check and the paired runs. `PINOT_CP`
can point to an already resolved classpath.

To reproduce the intermediate version in `07-mixed.log`, apply the linked
earlier patch to a third copy of the base checkout. Set `EARLIER` to that
copy. The only source difference from the final patch is in `AndDocIdSet`.

```bash
(
  cd "$OUT/run" || exit 1
  cp=${PINOT_CP:-$(cat classpath)}
  mkdir earlier-classes
  src=pinot-core/src/main/java/org/apache/pinot/core/operator/docidsets/AndDocIdSet.java
  javac -proc:none -cp "after:$cp" -d earlier-classes "$EARLIER/$src"
  java -cp "probe:earlier-classes:after:$cp" Mixed unguarded
)
```

## Draft for the owner

Is the nested scan plus bitmap case in scope for part 2? With a 1% index
and 10% nulls I measured 2,353 reads in place of 235,721 for the same
1,180 rows. The dense control showed why it matters to retain the old
path when the sibling bitmap is large. Would you prefer this restricted
rewrite or an extension to the pushdown modes?

Codex assisted with the patch, tests and measurements. The owner should
confirm the intended scope and reproduce the results before sharing.
