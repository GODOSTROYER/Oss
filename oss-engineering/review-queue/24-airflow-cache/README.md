# Airflow · Repeated task reads and log field checks

**Ready for owner review** · [Task reads](task-reads.diff) · [Field masking](log-fields.diff) · [Checks](checks.zip) · [Paired samples](measurements.json)

**Source** · apache/airflow [b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1](https://github.com/apache/airflow/tree/b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1)

The ranking grouped two problems. These patches touch different files and can
be reviewed and applied separately. The paired run included both. Neither
depends on the [socket reader change](../14-airflow-reader/).

## Draft A · Reuse a validated Dag for read-only task endpoints

Each request for a task or task list currently loads the latest serialized
Dag. On a warm read, select just the version ID, hash and last update time.
Reuse the decoded object only when all three match. The timestamp matters
when a bundle move changes the file location without changing the hash.
Use a fresh ORM identity on misses so a retained row cannot publish stale
decoded data. Evict a conflicting version entry when a rewrite is observed.

Only these two latest-version reads opt in. Keep cached read-only objects
separate from writable callers within the existing cache budget. Return a
validated response with independent parameter data so a caller changing a
nested value or schema cannot alter later responses.

AI assistance was used for the implementation, regression tests, measurements and draft.

### Verified on SQLite

- Five reads made **five SELECTs** on both versions. Deserializations fell
  from five to one. The 535-task response remained 305,305 bytes.
- For one task from that Dag, median process CPU fell from 76.0 to 2.1 ms.
  All six pairs improved. For the full list the medians were 375.5 and
  349.0 ms. Both list and cold operations were slower in two pairs. Cold
  reads reached 2.20 times baseline in one pair.
- The model, API helper and HTTP endpoint suites passed 47, 7 and 22 tests.
  All 47 model tests also passed with compression enabled. Six new tests
  depend on the new keyword. The independent HTTP regression failed against
  the clean server because it decoded twice. All seven passed with the patch.
- The probe also checks updates under a stable ID, same-hash moves, deletion
  and a previously decoded ORM row. An existing explicit-version lookup can
  still return stale data if a caller retains a DagVersion relationship
  across writes in one session. The regression checks that a subsequent
  request with a fresh identity map sees the update.

**Owner decision.** Coordinate with [#69814](https://github.com/apache/airflow/issues/69814)
before proposing a cache contract. Review write races and object ownership,
especially if another caller is added. The probe times direct route calls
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
  from 384 to 12. The SDK processor's CPU medians per line went from 109 to
  43 µs for short records and from 175 to 97 µs for nested records.
  The distinct-key control was slower in two of six pairs.
- This measures the processor with an in-memory sink. It excludes file I/O
  and task execution. It establishes no reduction in stored log size.

**Owner decision.** Review the six-field limit and invalidation with maintainers
of the [earlier masking work](https://github.com/apache/airflow/pull/75232).
The normalization code postdates [#71721](https://github.com/apache/airflow/issues/71721).
These results do not demonstrate a fix for that historical report.

## Replay

Use the [checkout instructions](../README.md#replay) with both patches applied.
Use Python 3.12.14 and a prepared Airflow test environment in
`UV_PROJECT_ENVIRONMENT`. The recorded run used the 3.4.1 core and 1.4.1
Task SDK dependency sets with standard, Git and Kubernetes providers, pytest
9.2.0, pytest-asyncio, pytest-timeout and pytest-unordered. Have Ruff and
OpenSSL on `PATH` and allow local socket pairs.

[check.sh](check.sh) uses the pin's model, route and shared code with
temporary databases. It loads the needed fixtures from the pinned
`devel-common` plugin by line range, avoiding the generated provider manifests
absent from the source archive. These are targeted tests outside Breeze.
The [probe](probe.py) builds an isolated source overlay for each process and
uses synthetic tasks and logs. It supports `--only dag` and `--only mask`.

```bash
bash "$CASE/check.sh" "$BASE" "$AFTER" "$OUT/checks"
runner="uv run --project $AFTER/airflow-core --no-sync python"
PYTHONHASHSEED=0 python3 "$CASE/../paired.py" "$OUT/airflow.json" \
  "$runner $CASE/probe.py $BASE" "$runner $CASE/probe.py $AFTER" --cpu 4
```
