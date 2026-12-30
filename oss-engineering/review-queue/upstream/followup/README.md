# Additional checks for work already in progress

[All 24 assessments](../../UPSTREAM.md) · [Matches](matches.csv) · [Queries](queries.csv) · [Airflow searches](../airflow/queries.csv) · [Totals](totals.json)

The most important new match was [Airflow draft 76706](https://github.com/apache/airflow/pull/76706).
It passes the four original Dag refresh tests, so the selected package for
rank 24 now contains only the log field change. The [new tests on the draft](../../24-airflow-cache/model-refresh/review-76706/)
exercise a different kind of reload. Spark's [mixed-qualifier test](../../10-spark/current/qualifiers.md)
also shows when the selected change needs the work in PR 59655.

## Coverage on 30 December 2026 UTC

| Search | Queries | Unique PRs within that search |
|---|---:|---:|
| PRs in all states updated from midnight through 11:31:47 UTC, with no keywords | 16 | 460 |
| Open PRs related to class names, methods and terms used by all 24 ranks | 109 | 251 |
| [Additional Airflow queries](../airflow/), including four date windows | 35 | 155 |

The first search includes all 15 projects and splits Airflow into two time
windows. The second uses quoted terms without a date limit. Each row has
a limit of 100. None of these 160 rows reached the limit. Results can
overlap between queries, change during collection or be absent from the
GitHub index.

Together the three searches returned **821 distinct PRs**. The
[archive](paths.json.gz) records 8,912 paths, including 96 PRs touching a
selected file and 26 others touching a comparison file. Of the 821, 510
were new to this review and 44 of those shared a path. Each PR is counted
once per repository. The [combined totals](totals.json) use the newer
record for repeat hits. The head revisions of all 78 shared-path hits
also present in the first comparison were unchanged between the two
collections.

## Other matches worth reviewing

- **Datasets, Polars and Zarr.** The twelve added Datasets matches leave
  the JAX and TensorFlow test locations intact. [Polars 31890](https://github.com/pola-rs/polars/pull/31890)
  touches the serializer error mapping replaced by [31832](https://github.com/pola-rs/polars/pull/31832).
  Preserve the richer error if those branches meet. The test has a
  separate insertion point. [Zarr 3332](https://github.com/zarr-developers/zarr-python/pull/3332)
  changes codec metadata on an older branch without the fused pipeline.
- **Arrow, Vortex and Dagster.** [Arrow 12779](https://github.com/apache/arrow-rs/pull/12779)
  adds a dictionary concatenation test. [Vortex 13068](https://github.com/vortex-data/vortex/pull/13068)
  changes filtering and aggregation. [13119](https://github.com/vortex-data/vortex/pull/13119)
  adds a ZigZag sum path. The selected change concerns takes.
  [Dagster 34612](https://github.com/dagster-io/dagster/pull/34612)
  classifies timezone offsets for hourly iteration, separate from
  UTC freshness validation.
- **Delta Kernel and Karpenter.** The [3358](https://github.com/delta-io/delta-kernel-rs/pull/3358)
  and [3359](https://github.com/delta-io/delta-kernel-rs/pull/3359)
  drafts add partition handling. Check the surrounding stream fields
  when rebasing. In Karpenter, [3737](https://github.com/kubernetes-sigs/karpenter/pull/3737)
  changes suite imports and [3441](https://github.com/kubernetes-sigs/karpenter/pull/3441)
  changes a nearby clock call. Neither implements the deletion cadence.
- **Airflow.** [79071](https://github.com/apache/airflow/pull/79071) changes
  request EOF and when failures are reported. [77873](https://github.com/apache/airflow/pull/77873)
  changes signal handling. Both are distinct from copying a single tail per
  socket read. See the [separate comparison](../airflow/) for cache work.

Run `python3 -B ../followup.py` from this folder to recompute the two
match counts and combined totals from saved filenames. This checks the
records offline. It cannot discover subsequent activity or judge the
behavior of a patch.
