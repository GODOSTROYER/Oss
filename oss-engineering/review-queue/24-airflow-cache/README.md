# Airflow · Repeated task reads and log field checks

**Cache revision under test** · [All contributions](../HANDOFF.md) · [Task reads](task-reads.diff) · [Field masking](log-fields.diff) · [Checks](checks.zip) · [Paired samples](measurements.json)

**Source** · apache/airflow [b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1](https://github.com/apache/airflow/tree/b7dc9ed9d73d7f36bbb2cd683ccaf8bf602712a1)

The ranking grouped two problems. These patches touch different files and can
be reviewed and applied separately. The paired run included both. Neither
depends on the [socket reader change](../14-airflow-reader/).

## Current checkpoint

The log masking patch passed 222 tests again with one expected failure.
The task cache is under review after a delayed version lookup populated
an older entry despite a later read validating the latest task. The [overlap
replay](overlap.py) runs both lookup orders against a temporary SQLite
database. The original and the earlier patch both returned the old owner
immediately. A second latest request refreshed the original. The earlier
patch still served the old owner.

The revision drops both entries on a conflicting version fill. An intermediate
fix dropped only the read-only entry and failed two writable refresh tests,
including a file move that kept the same hash. See `24-overlap-earlier.log`
and `24-intermediate.log` in the checks.

In a separate SQLite check, refreshing mapped columns on a retained row
could pair the previous decoded Dag with the new hash. A fresh explicit read
then served old data even after forced hash validation. Isolating the ORM
identity on every cache fill passed all four [retained-row cases](retained.py)
in the focused trial. The logs in `24-retained.log` distinguish the original,
intermediate and revised code. The revised patch passed 52 model tests, seven helper
tests and 22 public task API tests. The selected baseline had 11 failures on the
new keyword and one on two decodes instead of one. See the `24-revised-*.log`
excerpts. The compressed, standalone overlap and paired runs are pending.

The task results below and paired samples describe the [earlier version](https://github.com/GODOSTROYER/Oss/tree/cd0a2f02239679da55489ba77a45f15ff7a941eb/oss-engineering/review-queue/24-airflow-cache).

## Draft A · Reuse a validated Dag for read-only task endpoints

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

### Earlier SQLite measurements

- Five reads made **five SELECTs** on both versions. Deserializations fell
  from five to one. SQLite reported a length of 305,305 for the stored
  serialized DAG with 535 tasks on both versions. The probe checked task counts and IDs using direct route calls.
  The HTTP suite used smaller fixtures.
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
  across writes in one session. The earlier test cleared the session before
  reading the explicit version. It did not test reuse of that retained row.

**Owner decision.** Coordinate with [#69814](https://github.com/apache/airflow/issues/69814)
before proposing a cache contract. Review write races and object ownership,
especially if another caller is added. A fresh identity on a cache miss
can issue a query even if a caller is retaining the version in its session.
In a session without autoflush the query can miss pending changes. The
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
