# Has someone already done this work?

[All 24 contributions](HANDOFF.md) · [Selected patches](SELECTED.md) · [First search](upstream/matches.csv) · [Additional matches](upstream/followup/matches.csv)

**Ranks 3, 4, 9 and 14 are feedback on existing PRs.**
For the other 20, the selected changes still have a
distinct scope in the public work checked here. This includes two narrowed
Arrow changes at ranks 11 and 17. Rank 24 now selects log masking only.
The [additional search](upstream/followup/) found an existing Airflow
draft that passes all four of the original retained-row regressions.
The Ray v1 idea at rank 16 already has code from the issue author. Credit
that work and coordinate before proposing a refinement.

No merged implementation covering an entire selected change surfaced.
This is a snapshot of public activity. It cannot establish priority,
reserve an issue or rule out private branches, unposted work or search
misses. No upstream issues, comments or PRs were submitted.

## Review by contribution

PR links are open unless labelled draft, merged or closed. Closed means
closed without merging in this table. Each number in the first column
links to this repository's build and review notes. A partial change
addresses one part of a broader issue.

| Rank and notes | Assessment | Existing work and remaining scope |
|---|---|---|
| [1 · Arrow Rust · sort sliced List and LargeList arrays](../pull-requests/arrow-rs-sort-sliced/CONTRIBUTION-REPORT.md) | Separate | The List and LargeList pair applies on [12823](https://github.com/apache/arrow-rs/pull/12823) (lexsort) and [13012](https://github.com/apache/arrow-rs/pull/13012) (run-end sorting). The assigned test migration in [12434](https://github.com/apache/arrow-rs/issues/12434) is separate. Keep ListView out of the fix. |
| [2 · Calcite · join planning](02-calcite/) | Separate | [CALCITE-7903](https://issues.apache.org/jira/browse/CALCITE-7903) is open. [4404 merged](https://github.com/apache/calcite/pull/4404) changes ordered offset and fetch. This work shares sort inputs and filters pure sorts out of EnumerableLimitRule. |
| [3 · Datasets · streamed JAX weights and TensorFlow IDs](03-datasets/) | Feedback | [9426](https://github.com/huggingface/datasets/pull/9426) changes framework formatting. Both streamed JAX and TensorFlow tests fail there. [9416](https://github.com/huggingface/datasets/pull/9416) and [9386 merged](https://github.com/huggingface/datasets/pull/9386) concern NumPy. Start with [the two regressions](03-datasets/review-9426/). |
| [4 · Polars · LazyFrame IPC chunk compatibility](04-polars/) | Feedback | [31832](https://github.com/pola-rs/polars/pull/31832) already addresses [25707](https://github.com/pola-rs/polars/issues/25707). Offer the cross-format test for legacy and binary chunks. The standalone reader remains a comparison. Observe the project’s authorship rules. |
| [5 · Vortex · dictionary takes](05-vortex/) | Coordinate | [12071](https://github.com/vortex-data/vortex/issues/12071) remains open. [12048 merged](https://github.com/vortex-data/vortex/pull/12048) dropped its ZigZag take guard. [12225 merged](https://github.com/vortex-data/vortex/pull/12225) fuses compressed codes. This change decides when to decode the values first. Review FoR against [11906 draft](https://github.com/vortex-data/vortex/pull/11906) and the Widen test assumption against [11901 draft](https://github.com/vortex-data/vortex/pull/11901). [12823](https://github.com/vortex-data/vortex/pull/12823) covers Patched. |
| [6 · Dagster · avoid repeated cron freshness validation](06-dagster/) | Coordinate | [34679](https://github.com/dagster-io/dagster/pull/34679) addresses timestamp retention in [34675](https://github.com/dagster-io/dagster/issues/34675). This patch avoids sampling common schedules. [33952](https://github.com/dagster-io/dagster/pull/33952) replaces its parser and would break the [selected patch and test assumptions](06-dagster/current/cron33952/). Remeasure if it lands. |
| [7 · Pinot · nullable scans](07-pinot/) | Partial | [20464 merged](https://github.com/apache/pinot/pull/20464) covers dictionary expressions. [19408 merged](https://github.com/apache/pinot/pull/19408) and [19589 merged](https://github.com/apache/pinot/pull/19589) already push restrictions when enabled. The remaining work covers part of [20465](https://github.com/apache/pinot/issues/20465), a selective bitmap and nested nullable single-value scan with pushdown off. [20407](https://github.com/apache/pinot/pull/20407) concerns multi-value expressions. |
| [8 · Tokenizers · word cache storage](08-tokenizers/) | Separate | [2929](https://github.com/huggingface/tokenizers/pull/2929) covers pooled scratch in [2927](https://github.com/huggingface/tokenizers/issues/2927). The word cache fix passed alongside it. [2867](https://github.com/huggingface/tokenizers/pull/2867) and [2868](https://github.com/huggingface/tokenizers/pull/2868) grow the word table and logical budget. They leave excess reservation after ordinary eviction. |
| [9 · Zarr · cancellation in fused v2 reads and writes](09-zarr/) | Feedback | [4780](https://github.com/zarr-developers/zarr-python/pull/4780) addresses [4293](https://github.com/zarr-developers/zarr-python/issues/4293) with inline raw reads and small writes. [Cancellation tests](09-zarr/review-4780/) fail there. They pass on [4783](https://github.com/zarr-developers/zarr-python/pull/4783), which avoids a write copy. Keep the older read optimization archived. |
| [10 · Spark · nested SQL expressions](10-spark/) | Coordinate | [SPARK-62350](https://issues.apache.org/jira/browse/SPARK-62350) remains open. Our early fold and [59655](https://github.com/apache/spark/pull/59655) address different steps. [Together](10-spark/current/qualifiers.md) they handle references with different qualifiers. Check rule order with [60869](https://github.com/apache/spark/pull/60869), [61370](https://github.com/apache/spark/pull/61370) and [61650](https://github.com/apache/spark/pull/61650). [60816 closed](https://github.com/apache/spark/pull/60816) and [61167 closed](https://github.com/apache/spark/pull/61167) did not resolve the ticket. |
| [11 · Parquet · defer dictionary index allocation](11-parquet/) | Narrowed | [12947](https://github.com/apache/arrow-rs/pull/12947) overlaps the earlier dictionary value gather in [11303](https://github.com/apache/arrow-rs/issues/11303). [11168 merged](https://github.com/apache/arrow-rs/pull/11168) concerns deferred page decoding. The selected index scratch change applies to [12947](https://github.com/apache/arrow-rs/pull/12947) and passed the same decoder matrix. |
| [12 · Delta Kernel · incremental scan keys](12-delta/) | Coordinate | The selected lookup avoids a duplicate key allocation in [3235](https://github.com/delta-io/delta-kernel-rs/issues/3235). [4102](https://github.com/delta-io/delta-kernel-rs/pull/4102) covers checkpoints and [4577](https://github.com/delta-io/delta-kernel-rs/pull/4577) changes Remove tracking for stats. Revisit their interaction and the pruned re-add semantics in [4683](https://github.com/delta-io/delta-kernel-rs/issues/4683). |
| [13 · Karpenter · reduce termination polling](13-karpenter/) | Partial | This reduces repeat polling after a pending delete. [3610](https://github.com/kubernetes-sigs/karpenter/pull/3610) configures retries on errors. [3744](https://github.com/kubernetes-sigs/karpenter/issues/3744) covers broader provider traffic. A [provider volunteer](https://github.com/aws/karpenter-provider-aws/issues/10048#issuecomment-8166776687) proposed batching. Keep API savings separate from controller call counts. |
| [14 · Airflow · copy the unfinished log line once](14-airflow-reader/) | Feedback | [80165 draft](https://github.com/apache/airflow/pull/80165) already carries the scan cursor. The [follow-up](14-airflow-reader/tail/) copies the suffix once per read. Credit [71669 closed](https://github.com/apache/airflow/pull/71669). [79253](https://github.com/apache/airflow/pull/79253) handles trigger finalization. No claim that [66158](https://github.com/apache/airflow/issues/66158) is fixed. |
| [15 · Ballista · pipeline backpressure](15-ballista/) | Coordinate | [2670 merged](https://github.com/apache/datafusion-ballista/pull/2670) introduced the writer, [2671 merged](https://github.com/apache/datafusion-ballista/pull/2671) and [2980 merged](https://github.com/apache/datafusion-ballista/pull/2980) handle HLL collection. The selected benchmark addresses the measurement request in [2674](https://github.com/apache/datafusion-ballista/issues/2674). [2809 draft](https://github.com/apache/datafusion-ballista/pull/2809) changes compression and conflicts in four benchmark regions. The [queue probe](15-ballista/queue-progress/) is independent. |
| [16 · Ray v1 · repeated demands](16-ray-demand/) | Credit first | The author of [63812](https://github.com/ray-project/ray/issues/63812) already batches launches and avoids repeated scans. [This refinement](upstream/ray/) uses measured fit, a first-candidate cursor and scorer and numeric guards. Coordinate on v1 first. [67807 merged](https://github.com/ray-project/ray/pull/67807) covers v2. |
| [17 · Arrow Rust · Base64 decode capacity](17-base64/) | Narrowed | [12910](https://github.com/apache/arrow-rs/pull/12910) already handles retained null payloads in [11082](https://github.com/apache/arrow-rs/issues/11082). Use the new capacity change and tests separately. The [adaptation](17-base64/engine/) passed 498 tests on that PR. |
| [18 · Arrow Rust · ListView concatenation](18-listview/) | Separate | [12938 merged](https://github.com/apache/arrow-rs/pull/12938) concerns Utf8View and BinaryView buffers. [12595 draft](https://github.com/apache/arrow-rs/pull/12595) sizes List and Map offsets. [12185 draft](https://github.com/apache/arrow-rs/pull/12185) narrows ListViews for IPC. This change trims the in-memory concat interval and preserves nonempty null views. |
| [19 · Arrow Rust · run-end extension](19-run-ends/) | Separate | [11546 merged](https://github.com/apache/arrow-rs/pull/11546) corrected slice offsets. [12506](https://github.com/apache/arrow-rs/pull/12506) targets physical-index lookup and [12852](https://github.com/apache/arrow-rs/pull/12852) handles child rollback. The selected patch bounds work during extension of a run-end encoded range. |
| [20 · Arrow Rust · dense unions](20-union/) | Coordinate | [11771 merged](https://github.com/apache/arrow-rs/pull/11771) fixed union ordering. [12235 draft](https://github.com/apache/arrow-rs/pull/12235) changes the same row encoder and still converts full children. The [draft-specific adaptation](arrow-current/compat/) slices rows and logical nulls together. [12186 draft](https://github.com/apache/arrow-rs/pull/12186) applies similar bounds in IPC. |
| [21 · Arrow Rust · dictionary comparisons and LIKE](21-dictionary/) | Separate | [12933 closed](https://github.com/apache/arrow-rs/pull/12933) and [12950 closed](https://github.com/apache/arrow-rs/pull/12950) specialized ILIKE and fixed binary comparisons. [12127 closed](https://github.com/apache/arrow-rs/pull/12127) optimized result expansion. The selected change evaluates sparse dictionary keys selectively. Recheck the cutoff and the distinct-key regression. |
| [22 · Arrow Rust · binary casts](22-casts/) | Coordinate | [13012](https://github.com/apache/arrow-rs/pull/13012) changes a shared binary import and another cast path. The [import adjustment](arrow-current/compat/) preserves the selected cast logic on that branch. [11359 merged](https://github.com/apache/arrow-rs/pull/11359) fixes list and map inputs. |
| [23 · Ray v2 · placement groups](23-ray-groups/) | Coordinate | [64175 merged](https://github.com/ray-project/ray/pull/64175) and [65171 merged](https://github.com/ray-project/ray/pull/65171) filter exhausted nodes. [67807 merged](https://github.com/ray-project/ray/pull/67807) batches requests, [68238 merged](https://github.com/ray-project/ray/pull/68238) reduces rescoring and [68819 merged](https://github.com/ray-project/ray/pull/68819) adds a shallow snapshot. [This change](upstream/ray/) removes a second copy. Recheck label changes with [67120 draft](https://github.com/ray-project/ray/pull/67120), [68678](https://github.com/ray-project/ray/pull/68678) and [68679](https://github.com/ray-project/ray/pull/68679). |
| [24 · Airflow · log field decisions](24-airflow-cache/) | Narrowed | Review six log fields only. Coordinate on [71721](https://github.com/apache/airflow/issues/71721). [75232 closed](https://github.com/apache/airflow/pull/75232) and [69815 closed](https://github.com/apache/airflow/pull/69815) cover earlier attempts. [76706 draft](https://github.com/apache/airflow/pull/76706) passes the original Dag reload tests. The [repopulation cases](24-airflow-cache/model-refresh/review-76706/) are feedback. [80068](https://github.com/apache/airflow/pull/80068) concerns [69814](https://github.com/apache/airflow/issues/69814) and [68336 merged](https://github.com/apache/airflow/pull/68336) refreshes bundle metadata. See the [Airflow search](upstream/airflow/). |

## What was checked

Across both searches, **579 queries returned 2,165 distinct PRs**
alongside issue and commit results. **349 PRs** touched at least
one selected file (113 open, 157 merged, 79 closed without merging).
Including earlier work gives **435 PRs**. The [additional pass](upstream/followup/)
contributed 510 new PRs, including 44 new file matches.
These are counts of PRs touching a path. They cannot measure duplicated behavior.

Searches ran on 30 December 2026 UTC. The [follow-up reference check](upstream/references.csv)
ended on 2026-12-30 at 11:47 UTC. It covered 18 GitHub issues and their public
comments, 104 selected PRs (44 open, 22 open drafts,
29 merged, 9 closed without merging) and all 15 source branches.
The issues include one related AWS provider issue. All were open.
The separate Apache Jira check found CALCITE-7903 and SPARK-62350
open and unassigned. The [Arrow compatibility checks](arrow-current/compat/)
include actual builds on two PR heads. The [branch comparison](upstream/details/)
checks 37 paths across nine branches in Vortex, Spark, Delta and Karpenter.
Four have conflicts with the selected changes. Two of those already
conflicted with the unchanged snapshots.

### Original search, compared to the revised selection

| Check | Count | What it counts |
|---|---:|---|
| Searches | 419 | PRs in all states, open PRs, issues and commits |
| PRs | 1,655 | Distinct repository and PR number pairs returned |
| Open | 649 | Includes drafts |
| Closed | 1,006 | Includes merges |
| Selected files | 309 | PRs sharing a selected path, including 74 open, 157 merged and 78 closed without merging |
| All tracked files | 391 | Also include earlier experiments and the upstream V2 test path, giving 105 open, 183 merged and 103 closed without merging |

The [first search queries](upstream/queries.csv) retain the rank, repository, search
terms, limit and returned IDs. They include issue numbers, class and
function names, symptoms and alternative terminology. The open follow-up
pass revisited broad results with an open-only filter. 61 queries
reached their result limit. The search index may lag. A file match is
a reason to inspect a change. It can be a test, shared import or unrelated
function. Related work can also use a different file or repository.

The [filename archive](upstream/paths.json.gz) contains 20,704 returned
paths across the PRs. The comparison checks each path against all ranks
in that repository. It counts each PR once even if several ranks match.
The [match table](upstream/matches.csv) includes head revisions and shared
paths. GitHub omitted large patch sections for Ray 67120 and 67222.
The relevant scheduler and test files were checked at their head commits.
No raw PR discussions or third-party patches are included in this archive.

## Source changes since the selected snapshots

The [selected list](SELECTED.md) gives the exact base of each exported
patch. The branch check below is separate. A path comparison checks
applicability and does not confer test results on a newer checkout.

| Repository | Selected | Observed | Commits ahead | Change |
|---|---|---|---:|---|
| apache/airflow | [`652d7267`](https://github.com/apache/airflow/tree/652d726721ae359dbdaa91e7cbc368ea23fa229f) | [`9a7dbfd3`](https://github.com/apache/airflow/tree/9a7dbfd3270b56cdebea92e529c4a530ab0b4d7f) | [8](https://github.com/apache/airflow/compare/652d726721ae359dbdaa91e7cbc368ea23fa229f...9a7dbfd3270b56cdebea92e529c4a530ab0b4d7f) | The six reader, model and masker paths are unchanged. The combined run used f458d605. |
| apache/arrow-rs | [`709214ce`](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7) | [`709214ce`](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7) | 0 | Same revision. |
| apache/calcite | [`190f1ef1`](https://github.com/apache/calcite/tree/190f1ef14c2f22218f84f03a0dedbe9ecf9dd414) | [`190f1ef1`](https://github.com/apache/calcite/tree/190f1ef14c2f22218f84f03a0dedbe9ecf9dd414) | 0 | Same revision. |
| apache/datafusion-ballista | [`1cbfa362`](https://github.com/apache/datafusion-ballista/tree/1cbfa362ad19687112d5c57f682ffda30b5c555f) | [`076d1a88`](https://github.com/apache/datafusion-ballista/tree/076d1a883d7378e7f8358a8e326625ba4635d1be) | [1](https://github.com/apache/datafusion-ballista/compare/1cbfa362ad19687112d5c57f682ffda30b5c555f...076d1a883d7378e7f8358a8e326625ba4635d1be) | The staged writer changed. Both revisions passed the queue comparison. |
| apache/pinot | [`167b8612`](https://github.com/apache/pinot/tree/167b8612b13abc55fd8624b611ac7e5ce6fc19ab) | [`15bbfdd7`](https://github.com/apache/pinot/tree/15bbfdd77f97282e794b120cc84b719f9478e8b2) | [1](https://github.com/apache/pinot/compare/167b8612b13abc55fd8624b611ac7e5ce6fc19ab...15bbfdd77f97282e794b120cc84b719f9478e8b2) | The new DDL tests are outside the three target files. |
| apache/spark | [`90c2e97b`](https://github.com/apache/spark/tree/90c2e97b3256b8fa3fe9415e58ba11a33bb2c8bc) | [`eeea0738`](https://github.com/apache/spark/tree/eeea07384d43f1e3c73629634b5fca827cb08b9f) | [3](https://github.com/apache/spark/compare/90c2e97b3256b8fa3fe9415e58ba11a33bb2c8bc...eeea07384d43f1e3c73629634b5fca827cb08b9f) | Optimizer.scala changed for UNION. The [second Catalyst build](10-spark/current/native.md) matched all 779 named outcomes. |
| dagster-io/dagster | [`f368dc5f`](https://github.com/dagster-io/dagster/tree/f368dc5fc892f5de8ebfe2dd7d39fe668da0ef12) | [`f368dc5f`](https://github.com/dagster-io/dagster/tree/f368dc5fc892f5de8ebfe2dd7d39fe668da0ef12) | 0 | Same revision. |
| delta-io/delta-kernel-rs | [`d2b28655`](https://github.com/delta-io/delta-kernel-rs/tree/d2b28655c81b2e893786b1d9780d4c48cd212053) | [`d2b28655`](https://github.com/delta-io/delta-kernel-rs/tree/d2b28655c81b2e893786b1d9780d4c48cd212053) | 0 | Same revision. |
| huggingface/datasets | [`5ab545f9`](https://github.com/huggingface/datasets/tree/5ab545f9b35dfd85413b17870f54bbf70d357ba6) | [`5ab545f9`](https://github.com/huggingface/datasets/tree/5ab545f9b35dfd85413b17870f54bbf70d357ba6) | 0 | Same revision. |
| huggingface/tokenizers | [`cf454e3f`](https://github.com/huggingface/tokenizers/tree/cf454e3fe7a72d5605b421c119a9ad437417284c) | [`cf454e3f`](https://github.com/huggingface/tokenizers/tree/cf454e3fe7a72d5605b421c119a9ad437417284c) | 0 | Same revision. |
| kubernetes-sigs/karpenter | [`1d3c5062`](https://github.com/kubernetes-sigs/karpenter/tree/1d3c506231753c815f364bd1d4a0a522a4066b89) | [`1d3c5062`](https://github.com/kubernetes-sigs/karpenter/tree/1d3c506231753c815f364bd1d4a0a522a4066b89) | 0 | Same revision. |
| pola-rs/polars | [`5017d1e8`](https://github.com/pola-rs/polars/tree/5017d1e882882dcc40a643eb09437b5fa7622104) | [`e6f98ba3`](https://github.com/pola-rs/polars/tree/e6f98ba397b2c50160bfcb84a0435e102915e18f) | [3](https://github.com/pola-rs/polars/compare/5017d1e882882dcc40a643eb09437b5fa7622104...e6f98ba397b2c50160bfcb84a0435e102915e18f) | The plan test target is unchanged. Cargo.lock changed. |
| ray-project/ray | [`81b15752`](https://github.com/ray-project/ray/tree/81b15752d806b82afeb994e14b750aff350af7e8) | [`81b15752`](https://github.com/ray-project/ray/tree/81b15752d806b82afeb994e14b750aff350af7e8) | 0 | Same revision. |
| vortex-data/vortex | [`dbb05aa2`](https://github.com/vortex-data/vortex/tree/dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1) | [`dbb05aa2`](https://github.com/vortex-data/vortex/tree/dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1) | 0 | Same revision. |
| zarr-developers/zarr-python | [`0627deec`](https://github.com/zarr-developers/zarr-python/tree/0627deecb24f2c51db3a792525965c535e9b69e2) | [`0627deec`](https://github.com/zarr-developers/zarr-python/tree/0627deecb24f2c51db3a792525965c535e9b69e2) | 0 | Same revision. |

## Recheck the saved counts

Run `python3 -B upstream/check.py` from this directory in a full checkout.
It matches the [search scopes and totals](upstream/totals.json), recorded
PR IDs, path lists and selected changes against the two manifests. It
reconstructs the match table in memory. It does not contact GitHub or
Jira. Before upstream discussion, reopen the relevant links and check
for a new owner, a moved head or a newly merged change.
