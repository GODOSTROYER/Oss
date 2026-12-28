# Apply a selective bitmap before a nullable single-value scan

[Pinot issue 20465](https://github.com/apache/pinot/issues/20465) ·
[Research](../../research/dossiers/pinot-20465.md) ·
[Patch](change.diff) · [Measurements](measurements.json) · [Test records](checks.zip)

Reviewed against [ae3b30a9dc0403e57ba2055628687b74ad3a6e04](https://github.com/apache/pinot/tree/ae3b30a9dc0403e57ba2055628687b74ad3a6e04).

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
That structural test also matches masks unrelated to null handling. Comparing
cardinalities is a heuristic. It cannot predict intersection size or the
cost of materializing intermediate bitmaps. Review its cost for other
distributions and the change to empty-input cleanup independently.

## Checks and measurements

99 TestNG cases passed in the patched filter and iterator suites. With the
same tests on the original, 96 passed. Both child orders with pushdown off
and the case admitting only null rows failed as expected.

[The probe](Probe.java) drives the real filter operators over 262,161
in-memory INT values per column. Across 15 shapes it checks each returned
document ID against an independent expectation, compares scan statistics
with actual reader calls and verifies all reader contexts closed. Each
JVM rotates the cases for 16 warm-up rounds and 15 measured rounds.
The table reports reads and median per-thread allocation, plus the median
paired ratio of thread CPU time across six pairs.

| Case | Output rows | Reads before → after | Bytes before → after | CPU ratio |
|---|---:|---:|---:|---:|
| 1% index, 10% nulls | 1,180 | 235,721 → 2,353 | 230,920 → 53,752 | 0.045 |
| Two scans, 1% index | 528 | 471,705 → 3,170 | 455,320 → 96,400 | 0.060 |
| 50% index, 10% nulls | 58,681 | 235,721 → 117,724 | 258,680 → 258,424 | 0.569 |
| 99.99% index, rare matches | 2,361 | 235,721 → 235,721 | 63,832 → 63,832 | 0.907 |
| Streaming, first 10 | 10 | 256 → 256 | 83,632 → 83,632 | 0.890 |

The first row's CPU ratios ranged from 0.020 to 0.068. The dense rare-match
case ranged from 0.631 to 1.021 and streaming from 0.779 to 1.645. Neither
control establishes a timing gain. An earlier unconditional rewrite increased
dense-case allocation by about 44%, which motivated the cardinality guard.
Standalone scans, the nested OR, eager pushdown and disabled null handling
retained their read counts. Recheck with Pinot's native build, JMH and real
segment layouts before extrapolating to query latency.

## Replay

Prepare both trees with the [queue instructions](../README.md#replay).
Use a JDK 25 HotSpot VM with thread CPU and allocation counters, Maven 3.9
and Python. The replay compiles the pinned document sets, iterators,
relevant filters, supporting sources and targeted tests with `javac`.
[The classpath](dependencies.xml) supplies the remaining Pinot 1.6.1
dependencies, RoaringBitmap 1.7.2, TestNG 7.12 and Mockito 5.25. This is a
source overlay. It does not cover the full Maven reactor or server.

```bash
export JAVA_TOOL_OPTIONS=-XX:ActiveProcessorCount=2
bash "$CASE/replay.sh" "$BASE" "$AFTER" "$OUT/run" --cpu 3
```

The script checks the expected failures first, then the patched suite
and paired runs. `PINOT_CP` can point to an already resolved classpath.

## Draft for the owner

Is the nested scan plus bitmap case in scope for part 2? With a 1% index
and 10% nulls I measured 2,353 reads in place of 235,721 for the same
1,180 rows. The dense control showed why it matters to retain the old
path when the sibling bitmap is large. Would you prefer this restricted
rewrite or an extension to the pushdown modes?

Codex assisted with the patch, tests and measurements. The owner should
confirm the intended scope and reproduce the results before sharing.
