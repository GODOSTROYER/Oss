# Selected patches for all 24 contributions

[Review status and results](HANDOFF.md) · [Source and patch hashes](current.json) · [Export utility](pick.py)

On 30 December 2026, **27 patches** applied cleanly to **54 files** across
**15 repositories** at the revisions below. These are the files to review.
Earlier proposals and controls stay in the individual packages. The four feedback
rows concern existing PRs. Ranks 3, 4 and 9 select tests. Rank 14
selects a test and a copy optimization adapted to main. For the PR
versions, see the [Datasets compatibility fix](03-datasets/review-9426/),
[Polars format checks](04-polars/review-31832/), [Zarr cancellation
checkpoints](09-zarr/review-4780/) and [Airflow follow-up](14-airflow-reader/tail/).
Rank 24 selects only the six log fields. Its separate [DAG reload
checks](24-airflow-cache/model-refresh/review-76706/) are feedback on draft
76706. Discuss feedback with the authors before proposing changes.

This is a source compatibility check. The test scope and actual build
revisions appear in the linked records. Many recorded runs used an
earlier revision with identical touched files. An application check does
not establish that a different revision passed its entire test suite.

## Download all 24 folders

The [ZIP](selected.zip) contains the 27 selected diffs, one
source and review stage record per rank, a short index and `SHA256SUMS`.
Use a separate clean checkout for each rank. Apply its files in numeric
order. Read the corresponding results and prior work before proposing
any changes.

In this directory, run `python3 -B bundle.py` to compare every ZIP entry
with a fresh export, or `python3 -B bundle.py --build "$OUT/review.zip"`
to make a new copy. The command requires an existing output directory
and leaves existing files alone.

## Open or export a patch

Use Python 3.10+ and Git from this directory in a full Oss checkout.
The utility runs without network access. The first command validates
the selected diff files and lists their source commits. The second
verifies **only the touched files** of an existing Tokenizers checkout
and exports the selected patch into a new directory.

```bash
python3 -B pick.py
python3 -B pick.py --case 8 --source "$TOKENIZERS" --export "$OUT/review"
git -C "$TOKENIZERS" apply --check "$OUT/review/08/"*.diff
```

Use absolute paths and an existing parent directory for `--export`.
Omit `--case` and `--source` to export all 24 folders. Each includes a
`SOURCE.txt` with the review stage and exact revision URL. File names
are numbered in review order. Use `--sources DIR` to verify all checkouts
together, using the directory keys printed by the first command.
The checker applies changes to disposable copies and compares SHA-256
hashes before and after. It does not edit the supplied working trees.

## Source revisions and files

| Rank | Review notes | Stage | Source revision | Selected files in order |
|---:|---|---|---|---|
| 1 | [Arrow Rust · sort sliced List and LargeList arrays](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md) | Review | [apache/arrow-rs `709214ce`](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7) | [0001-bench.diff](../implementation/arrow-rs-sort-sliced/list-only/0001-bench.diff) · [0002-fix.diff](../implementation/arrow-rs-sort-sliced/list-only/0002-fix.diff) |
| 2 | [Calcite · join planning](02-calcite/) | Review | [apache/calcite `190f1ef1`](https://github.com/apache/calcite/tree/190f1ef14c2f22218f84f03a0dedbe9ecf9dd414) | [change.diff](02-calcite/change.diff) |
| 3 | [Datasets · streamed JAX weights and TensorFlow IDs](03-datasets/) | Feedback | [huggingface/datasets `5ab545f9`](https://github.com/huggingface/datasets/tree/5ab545f9b35dfd85413b17870f54bbf70d357ba6) | [regression.diff](03-datasets/review-9426/regression.diff) |
| 4 | [Polars · LazyFrame IPC chunk compatibility](04-polars/) | Feedback | [pola-rs/polars `5017d1e8`](https://github.com/pola-rs/polars/tree/5017d1e882882dcc40a643eb09437b5fa7622104) | [chunks.diff](04-polars/review-31832/chunks.diff) |
| 5 | [Vortex · dictionary takes](05-vortex/) | Review | [vortex-data/vortex `dbb05aa2`](https://github.com/vortex-data/vortex/tree/dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1) | [change.diff](05-vortex/change.diff) |
| 6 | [Dagster · avoid repeated cron freshness validation](06-dagster/) | Review | [dagster-io/dagster `f368dc5f`](https://github.com/dagster-io/dagster/tree/f368dc5fc892f5de8ebfe2dd7d39fe668da0ef12) | [change.diff](06-dagster/change.diff) |
| 7 | [Pinot · nullable scans](07-pinot/) | Review | [apache/pinot `167b8612`](https://github.com/apache/pinot/tree/167b8612b13abc55fd8624b611ac7e5ce6fc19ab) | [change.diff](07-pinot/change.diff) |
| 8 | [Tokenizers · word cache storage](08-tokenizers/) | Review | [huggingface/tokenizers `cf454e3f`](https://github.com/huggingface/tokenizers/tree/cf454e3fe7a72d5605b421c119a9ad437417284c) | [cache.diff](08-tokenizers/word-cache/cache.diff) |
| 9 | [Zarr · cancellation in fused v2 reads and writes](09-zarr/) | Feedback | [zarr-developers/zarr-python `0627deec`](https://github.com/zarr-developers/zarr-python/tree/0627deecb24f2c51db3a792525965c535e9b69e2) | [tests-only.diff](09-zarr/review-4780/tests-only.diff) |
| 10 | [Spark · nested SQL expressions](10-spark/) | Review | [apache/spark `90c2e97b`](https://github.com/apache/spark/tree/90c2e97b3256b8fa3fe9415e58ba11a33bb2c8bc) | [optimizer.diff](10-spark/current/optimizer.diff) |
| 11 | [Parquet · defer dictionary index allocation](11-parquet/) | Review | [apache/arrow-rs `709214ce`](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7) | [scratch.diff](11-parquet/index/scratch.diff) |
| 12 | [Delta Kernel · incremental scan keys](12-delta/) | Review | [delta-io/delta-kernel-rs `d2b28655`](https://github.com/delta-io/delta-kernel-rs/tree/d2b28655c81b2e893786b1d9780d4c48cd212053) | [change.diff](12-delta/change.diff) |
| 13 | [Karpenter · reduce termination polling](13-karpenter/) | Review | [kubernetes-sigs/karpenter `1d3c5062`](https://github.com/kubernetes-sigs/karpenter/tree/1d3c506231753c815f364bd1d4a0a522a4066b89) | [change.diff](13-karpenter/change.diff) |
| 14 | [Airflow · copy the unfinished log line once](14-airflow-reader/) | Feedback | [apache/airflow `652d7267`](https://github.com/apache/airflow/tree/652d726721ae359dbdaa91e7cbc368ea23fa229f) | [test.diff](14-airflow-reader/tail/test.diff) · [once.diff](14-airflow-reader/tail/once.diff) |
| 15 | [Ballista · pipeline backpressure](15-ballista/) | Review | [apache/datafusion-ballista `1cbfa362`](https://github.com/apache/datafusion-ballista/tree/1cbfa362ad19687112d5c57f682ffda30b5c555f) | [change.diff](15-ballista/change.diff) |
| 16 | [Ray v1 · repeated demands](16-ray-demand/) | Review | [ray-project/ray `81b15752`](https://github.com/ray-project/ray/tree/81b15752d806b82afeb994e14b750aff350af7e8) | [change.diff](16-ray-demand/change.diff) |
| 17 | [Arrow Rust · Base64 decode capacity](17-base64/) | Review | [apache/arrow-rs `709214ce`](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7) | [regression.diff](17-base64/engine/regression.diff) · [decode.diff](17-base64/engine/decode.diff) |
| 18 | [Arrow Rust · ListView concatenation](18-listview/) | Review | [apache/arrow-rs `709214ce`](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7) | [change.diff](18-listview/change.diff) |
| 19 | [Arrow Rust · run-end extension](19-run-ends/) | Review | [apache/arrow-rs `709214ce`](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7) | [change.diff](19-run-ends/change.diff) |
| 20 | [Arrow Rust · dense unions](20-union/) | Review | [apache/arrow-rs `709214ce`](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7) | [change.diff](20-union/change.diff) |
| 21 | [Arrow Rust · dictionary comparisons and LIKE](21-dictionary/) | Review | [apache/arrow-rs `709214ce`](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7) | [change.diff](21-dictionary/change.diff) |
| 22 | [Arrow Rust · binary casts](22-casts/) | Review | [apache/arrow-rs `709214ce`](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7) | [casts.diff](22-casts/current/casts.diff) |
| 23 | [Ray v2 · placement groups](23-ray-groups/) | Review | [ray-project/ray `81b15752`](https://github.com/ray-project/ray/tree/81b15752d806b82afeb994e14b750aff350af7e8) | [change.diff](23-ray-groups/change.diff) |
| 24 | [Airflow · log field decisions](24-airflow-cache/) | Review | [apache/airflow `652d7267`](https://github.com/apache/airflow/tree/652d726721ae359dbdaa91e7cbc368ea23fa229f) | [log-fields.diff](24-airflow-cache/log-fields.diff) |
