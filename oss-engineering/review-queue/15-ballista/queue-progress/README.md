# Can a ready output progress while its neighbor is full?

[Rank 15](../) · [Ballista #2674](https://github.com/apache/datafusion-ballista/issues/2674) · [Native results](results.log)

The [benchmark patch](../change.diff) checks delivery once consumers resume.
This opt-in probe checks a different point in time, while the first consumer
still holds a full queue. It exercises Ballista's actual `drive_hashed`,
DataFusion's hash partitioner, the Arrow coalescers and the local registry.
The writer and the readers run on one Tokio task. A single poll advances the
writer until it blocks. The probe immediately polls the free reader. At capacity two,
the first wait is for the end marker. A timeout guards the final drain.

## Cases

One input supplies four-row batches. Each held output receives a complete
batch, then buffers three more rows. The next input batch contains enough
rows to complete every coalescer. A final four-row batch belongs to the
free output and detects input read-ahead. Every row ID is distinct.
The probe selects the IDs with the actual partitioner, so it needs no
fixed hash values.

| Queue slots | Held outputs | Action after observation | Rows read at observation | Peer rows sent by ordered writer | Peer rows sent with two writes |
| ---: | --- | --- | ---: | ---: | ---: |
| 1 | 0 | Resume | 12 of 16 | 0 | 4 |
| 1 | 0 | Drop reader | 12 of 16 | 0 | 4 |
| 1 | 1 | Resume | 12 of 16 | 4 | 4 |
| 2 | 0 | Resume | 16 of 16 | 8 | 8 |
| 1 | 0 and 1 | Resume | 20 of 24 | 0 | 0 |

The probe checks immediate batch availability and sender counters.
After release, every retained reader must receive the exact IDs in order.
The probe checks batch sizes and the writer's row, batch and Arrow byte
totals. Dropping a reader keeps the one previously queued batch in its
producer statistics and closes that output. The other reader still drains.

## Scope of the control

[probe.diff](probe.diff) adds two ignored tests. [window.diff](window.diff)
is a separate experimental comparison. It permits up to two concurrent
output writes for a single input batch. It finishes all writes before
reading the next batch. One full queue can leave a slot for a ready peer.
Two full queues consume both slots and still block a third output.

The experimental writer can retain additional coalesced data while waiting.
Its `write_time` metric counts overlapping waits together. The probe gives
no estimate of throughput, memory cost, multi-input contention or remote
Flight behavior. Keep the experiment separate from the rank-15 benchmark
submission. AI assisted with the experiment and checks.

## Revisions

The [raw transcripts](evidence.zip) are grouped by commit. Both checkouts
produced the [same results](results.log) across 400 observations in total.
The ordinary suites skip the two manual probes, which the script then
runs explicitly.

| Ballista revision | Ordered pipeline tests | Window pipeline tests | HLL and staged writer tests on the ordered binary |
| --- | ---: | ---: | ---: |
| [1cbfa362](https://github.com/apache/datafusion-ballista/tree/1cbfa362ad19687112d5c57f682ffda30b5c555f) | 28 | 28 | 74 |
| [076d1a88](https://github.com/apache/datafusion-ballista/tree/076d1a883d7378e7f8358a8e326625ba4635d1be) | 28 | 28 | 79 |

The package at `1cbfa362` also passed all 28 pipeline tests before either
experimental diff was added. Its HyperLogLog (HLL) and staged writer tests
ran separately on the ordered probe binary. The replay script includes those tests.

[Upstream #2980](https://github.com/apache/datafusion-ballista/pull/2980)
changed Int64 distinct-count collection in `hll.rs`, added test support,
and changed the tests in both staged writers. The five new cases account
for the difference above. The benchmark, pipelined writer, pipelined test
source and lockfile are byte-identical across the two upstream revisions.
All three diffs apply to both.

The original benchmark's sort mode enables distinct-count sketches by
default, so its Int64 input can use #2980's changed path. The pipelined
probe does not collect these sketches. The nine original benchmark runs
remain tied to `1cbfa362`. This check reruns the core tests on `076d1a88`
and makes no updated sort timing claim.

## Related work

[@andygrove](https://github.com/andygrove) added the pipelined exchange
operators and queue registry in [#2670](https://github.com/apache/datafusion-ballista/pull/2670).
The probe uses those operators to measure how much reaches a ready reader
while another queue is full. [#2671](https://github.com/apache/datafusion-ballista/pull/2671)
added HyperLogLog distinct counts for adaptive query planning and the
matching controls in `shuffle_bench`. This experiment leaves sketch
collection unchanged.

The same author's draft [#2809](https://github.com/apache/datafusion-ballista/pull/2809)
tests encoding Arrow IPC offsets as lengths before zstd compression. It
measures shuffle bytes and read-back time and excludes in-memory pipelined
shuffle. It shares `benchmarks/src/bin/shuffle_bench.rs` with the
[parent benchmark patch](../change.diff). In a [file-level comparison](compare-2809.log)
with Git 2.56.1, the draft's benchmark edits merged cleanly onto
`076d1a88`. Combining that result with the parent patch produced four
conflict regions across imports, the iteration loop and reporting.
Coordinate these benchmark edits before combining the changes. Both
experimental diffs here touch only `pipelined/writer.rs`.

To repeat this optional check, use a local clone containing the three
commits listed in [the log](compare-2809.log). The [comparison script](compare-2809.sh)
reads Git objects and writes to a temporary directory.

```bash
set -euo pipefail
bash compare-2809.sh "$BASE" | diff -u compare-2809.log -
```

## Replay

Use `BASE` for either clean Git checkout above. The script reads the tree
at `HEAD`. Run from this directory on Linux with Rust 1.101.0, rustfmt,
protoc, Cargo, Git, GNU coreutils and Python 3. The ordinary pipelined
suite includes loopback Flight tests. Use a fresh scratch directory.

```bash
set -euo pipefail
out=$(mktemp -d)
bash replay.sh "$BASE" "$out" | tee "$out/results.log"
diff -u results.log "$out/results.log"
```

[The script](replay.sh) verifies the Git tree and hashes of four files,
then applies the parent patch and probe in scratch space. Only the
second copy receives the experimental window. It checks rustfmt and the
native suites, repeats the five observations 20 times per variant, then
runs a separate assertion requiring the peer to progress. The ordered
writer must fail that assertion with 0 rows instead of 4. The experimental
control must pass it. Raw logs remain in `$out`. The full workspace lint
gate and optimized benchmarks remain outside these targeted debug tests.
