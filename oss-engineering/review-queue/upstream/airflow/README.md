# Airflow overlap check for ranks 14 and 24

**2026-12-30 UTC.** Treat the retained-row fix as feedback for [hussein-awala’s open draft #76706](https://github.com/apache/airflow/pull/76706). The narrower log-field and socket changes remain separate.

The [draft replay](../../24-airflow-cache/model-refresh/review-76706/) confirms
that the original refresh tests already pass there. The extra repopulation
tests exercise a different path.

## What changed in the assessment

- **Retained Dag rows.** [#76706 at `8089c8fa`](https://github.com/apache/airflow/blob/8089c8faa374ba56d5d85b3d4bed5ae07646ffb1/airflow-core/src/airflow/models/serialized_dag.py#L1165-L1175) clears `__data_cache` when SQLAlchemy expires a row. Its [regression](https://github.com/apache/airflow/blob/8089c8faa374ba56d5d85b3d4bed5ae07646ffb1/airflow-core/tests/unit/models/test_serialized_dag.py#L1394-L1411) loads one task, adds another in a separate session, rolls back the reader and checks the same object. Its [fixture](https://github.com/apache/airflow/blob/8089c8faa374ba56d5d85b3d4bed5ae07646ffb1/airflow-core/tests/unit/models/test_serialized_dag.py#L112-L128) covers both raw and compressed storage. The local tests add explicit refresh after owner changes and same-hash bundle moves. Compare those tests with the draft before proposing a competing fix. [#80068](https://github.com/apache/airflow/pull/80068) handles the separate DagBag lookup cache. [#69814](https://github.com/apache/airflow/issues/69814) had no comments.
- **Log fields.** Closed, unmerged [#75232](https://github.com/apache/airflow/pull/75232) proposed caching arbitrary key decisions. The local proposal restricts reuse to six standard keys. [#76518](https://github.com/apache/airflow/pull/76518) concerns list edits, [#78564](https://github.com/apache/airflow/pull/78564) input masking and [#74562](https://github.com/apache/airflow/pull/74562) supervisor benchmarks. Of two comments on [#71721](https://github.com/apache/airflow/issues/71721#issuecomment-5591527600), the latest was bhasker87’s September 8 offer to profile the regression.
- **Socket reader.** The last of four [#66158 comments](https://github.com/apache/airflow/issues/66158#issuecomment-5107956030) discussed rescanning and EOF on July 28. [#80165](https://github.com/apache/airflow/pull/80165) advances the search cursor but still slices the remaining buffer after every record. Keep the one-tail-copy test and change as feedback there. [#77873](https://github.com/apache/airflow/pull/77873) adds signal handling.

## Reproduce the search

Run each [query](queries.csv) on GitHub with `repo:apache/airflow is:pr is:open` and a limit of 100. The first four rows split `latest dag updated:>=2026-12-15` by update date. They found **13 + 16 + 42 + 53 = 124** distinct PRs, including all 100 in the original capped row. Seventeen of the extra 24 appeared in none of the original Airflow PR rows.

All 35 queries returned fewer than 100 each. Their union contained 155 PRs, 25 absent from the earlier Airflow PR rows. The unrestricted-date `"SerializedDagModel"` search found #76706, last updated December 9. List changed filenames on all 155 PRs and review matching patches. The 25 file matches across 24 PRs were

| Production file | PR numbers |
|---|---|
| `airflow-core/src/airflow/models/serialized_dag.py` | 68947, 76706, 77023, 78378, 78854, 79427, 79905, 80045, 80056 |
| `task-sdk/src/airflow/sdk/execution_time/supervisor.py` | 69688, 71307, 73783, 73816, 74571, 75297, 77873, 78567, 78617, 79231, 79508, 80165 |
| `shared/secrets_masker/src/airflow_shared/secrets_masker/secrets_masker.py` | 76518, 78483, 78564, 79231 |

No other reviewed patch implements the six-field limit or the single tail copy. The search table records source comparisons. Live results may change and PR text searches can miss changes outside the returned set.
