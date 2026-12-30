# Airflow · Reuse masking decisions for six log fields

**Ready for owner review** · Rank 24 · [Log field patch](log-fields.diff) · [Selected results](log-refresh/) · [All contributions](../HANDOFF.md)

**Original source** · apache/airflow [b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1](https://github.com/apache/airflow/tree/b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1)

Review [log-fields.diff](log-fields.diff) on
[Airflow 652d726](https://github.com/apache/airflow/tree/652d726721ae359dbdaa91e7cbc368ea23fa229f).
It reuses decisions about six standard field names while still masking
values and respecting configuration changes. The [current run](log-refresh/)
passed 224 tests with one expected failure and matched 118,000 decisions,
redactions and merges. Review the [earlier attempts and issue comments](../upstream/airflow/)
and coordinate on [issue 71721](https://github.com/apache/airflow/issues/71721).

## Separate feedback on serialized Dags

- [Draft 76706](https://github.com/apache/airflow/pull/76706) already clears
  cached data on expiration and passes all four of our original refresh
  tests. [Additional tests on the draft](model-refresh/review-76706/)
  reproduce stale data after `populate_existing`. The model-level
  reproducer uses a deliberate reload. We found no built-in endpoint
  or scheduler path triggering that sequence.
- The [standalone model change](model-refresh/) is retained for comparison.
  It passed 181 tests on `652d726`. The [combined run](combined/) with
  log masking and the socket reader passed 427 tests with one expected
  failure on `f458d605`. All 193 masked records arrived in order.
  These results overlap the individual runs.

### Endpoint cache on PR 80068

The [warm-cache supplement](warm-path/) targets only [PR 80068](https://github.com/apache/airflow/pull/80068). It
corrected all eight stale file locations in each 16-case comparison.
The 12 fixed-clock checks passed with the supplement on its own and
with both fixes. The four selected test files passed 189 tests with the
supplement alone and 193 with both. Checking compressed payloads adds
work on each cache hit. An explicit version lookup can still return a
stale path until a latest lookup refreshes the entry or it is evicted.

## Original paired experiment

[Task reads](task-reads.diff) remains a comparison with PR 80068.
The [checks](checks.zip) and [paired samples](measurements.json) below
combine that earlier endpoint patch with log masking. They do not measure
the archived model-only fix.

The two patches passed 303 tests with one expected failure. All 52 model
tests also passed with compression enabled. The paired measurements used
both patches, six fresh processes per version and synthetic inputs. Other
builds were active. The operation counts were stable. Treat CPU times as
exploratory, especially when the direction changed across pairs.

The [previous revision](https://github.com/GODOSTROYER/Oss/tree/cd0a2f02239679da55489ba77a45f15ff7a941eb/oss-engineering/review-queue/24-airflow-cache)
could serve an old owner when a slow version lookup finished after a newer
read. A partial fix left stale writable entries on a file move with the
same hash. A retained ORM row could also pair the old decoded Dag with a
refreshed hash. The earlier results remain in [the previous measurements](earlier-measurements.json)
and the check archive. Use `24-revised-*.log` for the new task runs.

## Draft A · Reuse a validated Dag for read-only task endpoints

**Comparison only.** [PR 80068](https://github.com/apache/airflow/pull/80068)
by aashish254 also reuses a cached Dag when the version and hash match.
Compare its latest lookup with these same-hash moves, response isolation and
overlapping reads before proposing changes. All numbers below compare this
repository’s experiments with the pinned source. They do not measure that PR.

A request for a task list or one task without `version_number` loads the
latest serialized Dag. On a warm read, select just the version ID, hash and last update time.
Reuse the decoded object only when all three match. The timestamp matters
when a bundle move changes the file location without changing the hash.
Use a fresh ORM identity on misses so a retained row cannot publish stale
decoded data. Evict an outdated version entry when a rewrite is observed.
If a version load finishes with conflicting metadata after a latest lookup,
discard both cache entries. Completion order cannot establish write order.

Only these two latest-version reads opt in. Keep cached read-only objects
separate from writable callers within the existing cache budget. This can use
two slots for one Dag. A one-slot cache may miss on alternating lookup types. Return a
validated response with independent parameter data so a caller changing a
nested value or schema cannot alter later responses.

AI assistance was used for the implementation, regression tests, measurements and draft.

### SQLite results

- All 52 model, seven helper and 22 public API checks passed. On the original,
  11 tests used an unsupported keyword. A separate HTTP test detected two
  decodes where one was expected.
- The [overlap replay](overlap.py) returned the new owner in both lookup
  orders. The original returned the old one immediately. The patch also kept
  all four [retained-row sequences](retained.py) fresh after the initial
  stale read. These include explicit and writable fills on either side of a
  latest read. The baseline retained stale data in three of the four.
- Five reads still made **five SELECTs**. The number of deserializations fell
  from **five to one** in all six pairs. SQLite reported a length of 305,311
  for the stored serialized Dag with 535 tasks on both versions. The probe
  used direct route calls and checked task counts and IDs. HTTP tests used
  smaller fixtures.
- Single-task median process CPU fell from 186.24 to 2.95 ms on the large
  Dag. All six pairs improved. Listing the tasks took 1,089.9 and 921.1 ms
  at the median, with two slower pairs. Cold reads took 148.2 and 115.4 ms,
  with one slower pair at 1.55 times baseline.

**Owner decision.** Coordinate with [#69814](https://github.com/apache/airflow/issues/69814)
and credit the [previous cache proposal](https://github.com/apache/airflow/pull/69815)
before proposing a cache contract. Review write races and object ownership,
especially if another caller is added. A fresh identity on a cache miss
can issue a query even if a caller is retaining the version in its session.
Airflow disables autoflush by default. Callers staging unsaved edits must flush
before using this read path. Explicit-version hits still validate by hash, so a
same-hash move can stay stale until a latest read or eviction. The
API uses a fixed operator-link setting. Changing that setting concurrently
is outside the tested contract. The probe times direct route calls
including response construction on SQLite. Production PostgreSQL and MySQL,
network latency and sustained concurrent updates remain unmeasured.

## Draft B · Reuse sensitivity decisions for six standard log keys

Repeated structured log records normalize the same six field names. Cache
the decision only for exact built-in strings equal to `event`, `filename`,
`level`, `lineno`, `logger` or `timestamp`. Invalidate on changes to the
configured list, including edits in place, and clear decisions on reset.
The cache holds no event values or arbitrary key names. Registered value
patterns still run.

AI assistance was used for the implementation, regression tests, measurements and draft.

### Verified on synthetic logs

- The shared masker suite passed 222 tests with one existing expected failure
  for traceback source. The [comparison](mask_equivalence.py) matched 118,000
  classification, merge and redaction checks across 2,000 configuration changes.
- For 32 cold-start records the counted non-word regex substitutions fell
  from 384 to 12. The SDK processor's median CPU per short record went from
  148.2 to 81.7 µs. All six pairs improved. Nested records went from
  381.9 to 253.9 µs at the median, with three slower pairs.
- Distinct keys were inconclusive. The medians rose from 16.2 to 19.1 µs.
  Four pairs improved, but one took 2.96 times baseline.
- This measures the processor with an in-memory sink. It excludes file I/O
  and task execution. It establishes no reduction in stored log size.

**Owner decision.** Review the six-field limit and invalidation with maintainers
of the [earlier masking work](https://github.com/apache/airflow/pull/75232).
The normalization code postdates [#71721](https://github.com/apache/airflow/issues/71721).
These results do not demonstrate a fix for that historical report.

## Replay

This reproduces the original paired experiment with `task-reads.diff` and
`log-fields.diff`. For the selected patch alone, use [the log field
replay](log-refresh/). Use the [checkout instructions](../README.md#replay)
for the original pair.
Use Python 3.12.14 and a prepared Airflow test environment in
`UV_PROJECT_ENVIRONMENT`. The recorded run used the 3.4.1 core and 1.4.1
Task SDK dependency sets with the standard and Git providers, the Kubernetes Python client, pytest
9.2.0, pytest-asyncio, pytest-timeout and pytest-unordered. Have Ruff and
OpenSSL on `PATH` and allow local socket pairs.

[check.sh](check.sh) uses the pin's model, route and shared code with
temporary databases. It loads the needed fixtures from the pinned
`devel-common` plugin by line range, avoiding the generated provider manifests
absent from the source archive. These are targeted tests outside Breeze. The original is expected to fail
eleven tests using the new keyword and the HTTP decode-count check. The
candidate must pass both overlapping request orders and all four retained-row
cases. The second set covers explicit and writable fills before and after a
latest request, followed by fresh, forced and cleared-cache checks.
The [probe](probe.py) builds an isolated source overlay for each process and
uses synthetic tasks and logs. It supports `--only dag` and `--only mask`.

```bash
bash "$CASE/check.sh" "$BASE" "$AFTER" "$OUT/checks"
runner="uv run --project $AFTER/airflow-core --no-sync python"
PYTHONHASHSEED=0 python3 "$CASE/../paired.py" "$OUT/airflow.json" \
  "$runner $CASE/probe.py $BASE" "$runner $CASE/probe.py $AFTER" --cpu 4
```
