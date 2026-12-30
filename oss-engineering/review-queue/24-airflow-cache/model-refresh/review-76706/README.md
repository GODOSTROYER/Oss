# Retained Dag rows on draft 76706

[Additional tests](repopulate.diff) · [Possible follow-up](refresh-event.diff) · [Before](draft-before.csv) · [After](draft-after.csv) · [Source comparison](../../../upstream/airflow/)

**Discuss with the draft author.** On [hussein-awala’s draft](https://github.com/apache/airflow/pull/76706)
at [8089c8fa](https://github.com/apache/airflow/tree/8089c8faa374ba56d5d85b3d4bed5ae07646ffb1),
the existing [expiration listener](https://github.com/apache/airflow/blob/8089c8faa374ba56d5d85b3d4bed5ae07646ffb1/airflow-core/src/airflow/models/serialized_dag.py#L1165-L1175)
already passes all four [earlier refresh tests](../model-refresh.diff).
The draft also includes a [rollback test](https://github.com/apache/airflow/blob/8089c8faa374ba56d5d85b3d4bed5ae07646ffb1/airflow-core/tests/unit/models/test_serialized_dag.py#L1394-L1411)
for both storage formats. The earlier standalone implementation is archived.
Rank 24 selects [log fields](../../log-fields.diff) only.

## When a retained object is repopulated

A writer updates a task owner or moves a Dag without changing its version.
The reader retains the same ORM instance. A query using
`populate_existing=True` replaces the mapped payload without expiring
the row. On the draft, `row.data` can still return the earlier decoded
dictionary. The [test](repopulate.diff) checks owner, path, version, hash
and reuse of the dictionary. Both owner and path cases failed in raw and
compressed storage. The [suggested listener](refresh-event.diff) drops the
dictionary on a full refresh or when a payload attribute refreshes.
It uses the invalidation method already in the draft.

This is a **model-level observation**. We found no built-in API or scheduler
path that explicitly repopulates a retained `SerializedDagModel` this way.
The [task routes](https://github.com/apache/airflow/blob/8089c8faa374ba56d5d85b3d4bed5ae07646ffb1/airflow-core/src/airflow/api_fastapi/core_api/routes/public/tasks.py#L77-L124)
use ordinary DagBag lookups. Ask whether supporting this ORM use justifies
another listener. The separate [warm DagBag cache](../../warm-path/)
has different invalidation rules.

## Local results

| Test on the draft | Draft | With the listener |
|---|---:|---:|
| Draft rollback tests | 2 passed | 2 passed |
| Earlier explicit refresh tests | 4 passed | 4 passed |
| Additional repopulation tests | 4 failed | 4 passed |
| Four test files including these cases | Not run | 196 passed |

The patched four-file run covered serialized Dag models, DagBag, the
API DagBag helper and public task routes. It emitted 30 warnings. The
focused ten tests are included in the 196. Ruff format and check passed
on the changed files. OpenAI Codex assisted with the tests, patch and
measurements.

The [SQLite probe](../probe.py) used a second session for each write.
Each line below covers two changes and all four combinations of raw and
compressed storage before and after. The numbers count current values
on the retained object. All eight repopulation cases also checked that
the mapped payload changed on the existing object.

| Reload | Draft | With the listener |
|---|---:|---:|
| Session refresh | 8/8 | 8/8 |
| Explicit expiration | 8/8 | 8/8 |
| Query with `populate_existing` | 0/8 | 8/8 |

## Repeat

From here, run `python3 -B ../check.py --draft` to check both saved tables.
For a new run, use the [same local environment](../README.md), an existing
Airflow clone containing the pinned draft commit and a fresh output path.
The script exports the draft, adds the earlier tests without their fix,
adds the new tests and applies the listener only on the second side.

```bash
FULL=1 bash ../replay.sh --draft-76706 "$AIRFLOW" "$OUT"
```

Only the new test and the listener supplement concern this draft.
The four-file run is local and does not cover every Airflow backend.
