# Downstream impact: who sorts sliced List / ListView / large Dictionary arrays

Date: 2026-12-25 UTC. arrow-rs read at `11f2fdb6`; DataFusion read at `3a99ec2`, run as published 56.0.0 with arrow 60.2.0.
`arrow-ord/src/sort.rs` in the published 60.2.0 is byte-identical to the pinned commit (VERIFIED with diff).

Counts and bytes are deterministic. **All times are indicative only** (shared 4-vCPU machine, load average 5 to 9; the same case varied by about 2x between two runs).

## Answer

- Most DataFusion queries do not hit this. It needs a sort on **exactly one** list-typed key, **no LIMIT**, and input batches that are slices of something bigger. Scalar and string keys, `ORDER BY ... LIMIT`, multi-key sorts and Parquet scans are unaffected.
- Queries that do meet the conditions exist in plain SQL and pay a lot: `ORDER BY tags` over one 262,144-row in-memory batch ranked 32x the needed elements, and 8x over an Arrow IPC file with 65,536-row batches.
- The worst case is `PartialSortExec`: 1,024x the needed elements at 8 rows per prefix. DataFusion only plans it for **unbounded** (streaming) inputs, which is a small audience.
- Direct callers of `sort_to_indices` who sort a big batch slice by slice are hit in full.
- I found no other project whose production code clearly passes sliced list columns to these kernels.
- Option A does nothing for dictionaries.

## 1. Inside arrow-rs (VERIFIED by reading)

`arrow-ord/src/sort.rs`: `child_rank` is called at 550 (dictionary), 571 (List), 591 (ListView), 613 (FixedSizeList).

| entry point | reaches them? |
|---|---|
| `sort_to_indices` (263), `sort_limit` (145), `sort` (43, non-primitive types) | yes |
| `lexsort_to_indices` (962), `lexsort` (913) | only with one column of a sortable type (971); two or more use comparators, no ranking |
| run-end encoded | slices its values, then calls `sort_to_indices`, so list or dictionary values inherit the problem |

A `limit` does not avoid the ranking. No other arrow-rs crate calls these kernels in non-test code; arrow-flight's `lexsort_to_indices` is its own row-format helper. A list child must be primitive, boolean, string or binary (`rank.rs:18`).

## 2. DataFusion

Paths are under `datafusion/`. VERIFIED by reading unless marked. Four non-test places call the kernels on a user's sort key.

| path | single list key | slices? |
|---|---|---|
| **SortExec, no LIMIT**: `physical-plan/src/sorts/sort.rs:1083` -> `stream.rs:445` | ranks | **yes**, see below |
| **PartialSortExec, several prefixes per batch**: `sorts/partial_sort.rs:644` slices each prefix, `:870` sorts it | ranks when exactly one key follows the sorted prefix | **yes, always**, once per distinct prefix |
| PartialSortExec, one prefix: `partial_sort.rs:822` | same | yes, if it sits in one batch (`batch.slice`, 726-727); concatenated otherwise |
| Aggregate spill: `aggregates/spill.rs:227` -> `stream.rs:445` | ranks | receives the whole buffered state, not `batch_size` slices |
| PiecewiseMergeJoin: `joins/piecewise_merge_join/classic_join.rs:279` | ranks | can be, but the join is off by default (`common/src/config.rs:1867`) |

Window functions with a single list `PARTITION BY` key reach the first row, through the SortExec below the window (MEASURED).

### Where SortExec's slices come from

- `DataSourceExec` wraps every source in `BatchSplitStream` (`datasource/src/source.rs:470`), which cuts batches above `batch_size` (8192) with `batch.slice` (`physical-plan/src/stream.rs:664`). So: MemTable or `read_batch` with large batches, and Arrow IPC files with large batches.
- Final aggregate output is built once and handed out in slices (`aggregates/aggregate_hash_table/common.rs:673`): `GROUP BY k ORDER BY array_agg(x)`.
- Unnest output larger than `batch_size` (`unnest.rs:303`). Read, not run.
- Hash repartition also slices (`repartition/mod.rs:1449`), but the parent is one reordered input batch and small pieces are copied together downstream, so the waste is small (INFERRED).

### What removes the slices

SortExec concatenates its input first, which drops hidden elements, when:

- the buffered input is reserved at under 1 MiB in total (`sort_in_place_threshold_bytes`), or
- there is one sort key and several batches fit in a 1 MiB run (`sort.rs:880`). A run of one batch is passed on uncopied, still a slice (`sort.rs:898`).

**This will change with the next arrow release.** 60.2.0 counts the parent's whole child as the size of every list slice, so slices never group. arrow-rs #12742 (`4e34cf68`, 2026-12-18, not in 60.2.0) counts only the visible range. After it, 8192-row slices should group and be copied when their rows are below about 64 bytes each. INFERRED from the size formula, not run: the "avg 4" case below would drop from 32 whole-child sorts to about 2, while "avg 16" would stay at 32. The spill path does not group runs (`sort.rs`, `coalesce_runs = false`), so it keeps its slices either way.

## 3. Not affected

| path | why |
|---|---|
| `ORDER BY list LIMIT k` | `TopK` (`sort.rs:1948`) uses the row format. MEASURED: 0 kernel calls |
| two or more sort keys | comparator path. MEASURED: 0 calls |
| merging sorted runs, SortPreservingMerge | list keys use the row format |
| Parquet scans | the reader builds a fresh list per batch. MEASURED: ranked = visible |
| `array_sort` | own implementation, which already slices to the visible span |
| `array_agg(... ORDER BY)`, `first_value`, window evaluation | row format or comparators |
| `approx_percentile_cont`, Parquet row-group reordering, window row-index sort | sort numbers or statistics, not list columns |
| bounded input already ordered by a prefix | `replace_with_partial_sort` returns early unless the input is unbounded (`physical-optimizer/src/ensure_requirements/enforce_sorting/mod.rs:195`) |
| FixedSizeList | slicing it slices the child |

## 4. End to end (MEASURED)

`e2e/`: SQL through published datafusion 56.0.0, arrow-ord replaced through `[patch.crates-io]`. The replacement (`arrow-ord-toggle/`, changes in `arrow-ord-toggle.diff`) holds both the original code and a quick Option A, chosen at run time, plus counters. One binary runs both, so this is not a separate build against the untouched crate. In section 5 the toggle's original path allocated exactly the same bytes as the crates.io crate.

262,144 rows (streams: 131,072). List<Int64> with random values. `target_partitions` = 1 unless noted. The program asserts that both kernels return an identical sort-key column; every case passed.

| query and source | ranked / visible, stock | MiB allocated, stock -> A | ms, stock -> A (indicative) |
|---|---:|---:|---:|
| `ORDER BY tags`, one in-memory batch, avg 4 items | 32.0x | 716 -> 97 | 600 -> 72 |
| same, avg 16 items | 32.0x | 2,818 -> 337 | 2,557 -> 183 |
| `row_number() OVER (PARTITION BY tags)`, avg 16 | 32.0x | 3,721 -> 1,240 | 4,251 -> 1,400 |
| `ORDER BY tags`, IPC file, 65,536-row batches, avg 16 | 8.0x | 935 -> 374 | 1,010 -> 255 |
| `GROUP BY` then `ORDER BY array_agg`, 1 partition | 8.0x | 541 -> 506 | 1,176 -> 1,097 |
| same, 4 partitions | 2.0x | 1,278 -> 1,272 | 2,900 -> 2,869 |
| unbounded, ordered by ts, `ORDER BY ts, tags`, 8 rows per ts | 1,024x | 20,515 -> 43 | 25,016 -> 26 |
| same, 100 rows per ts | 81x | 1,638 -> 36 | 2,343 -> 34 |
| same, 1000 rows per ts | 7.4x | 166 -> 37 | 217 -> 38 |
| control: Parquet file, `ORDER BY tags` | 1.0x | 462 -> 462 | 303 -> 303 |
| control: `ORDER BY tags LIMIT 10` | no calls | 73 -> 73 | 56 -> 60 |
| control: `ORDER BY tags, id` | no calls | 254 -> 254 | 172 -> 159 |
| control: stream, `ORDER BY ts, tags, id` | no calls | 25 -> 25 | 19 -> 19 |

Repeating the first two with 4 partitions gave the same counts and bytes (`e2e-results-run2.md`).

How to read this:

- The data was built to hit the path: one large batch, single list key, no LIMIT. It shows the cost when hit, not how often that happens.
- The aggregate query gains nothing you would notice; the sort is a small part of it. The SQL has a wide padding column.
- The stream is a finite list of batches declared unbounded so that the query ends.
- Dictionary in the same stream (1,000 values): 125 ranked per key at 8 rows per ts, 10 at 100, 1.0 at 1000. Option A does not change it.

Build: 25 min at `-j 2`, plus 2 min to add the 4-partition cases. The build directory has been deleted.

## 5. No engine: one big batch sorted 8192 rows at a time (MEASURED)

`slices/`: 262,144 rows, 32 pieces, untouched crates.io arrow-ord 60.2.0 against Option A. "Fresh" means rebuilt arrays with the same rows. Total bytes requested:

| type | slices, stock | fresh, stock | ratio | slices, Option A | ms: slices stock / fresh stock / slices A |
|---|---:|---:|---:|---:|---:|
| List<Int64>, avg 8 | 1,350,674,464 | 47,974,004 | 28.2x | 50,070,568 | 3,545 / 132 / 89 |
| ListView<Int64>, avg 8 | 1,350,952,960 | 50,345,480 | 26.8x | 50,349,064 | 4,177 / 94 / 84 |
| Dictionary, 100 values | 4,285,696 | 4,285,696 | 1.0x | unchanged | 2 / 2 / 2 |
| Dictionary, 131,072 values | 121,636,608 | 11,310,196 | 10.8x | unchanged | 548 / 21 / 427 (same code, noise) |

Sorted values were compared between stock and Option A for every piece and matched.

## 6. Other arrow-rs users

I made shallow clones on 2026-12-25, searched for the kernel names and `SortExec::new`, and read the call sites named below. This was a search, not a full trace of each project. The clones are deleted.

| project (commit) | what I read | sliced list or dictionary key? |
|---|---|---|
| DataFusion Comet (`6cbd07f8`) | `native/spark-expr/src/map_funcs/map_sort.rs:162` sorts a slice of the key column **once per map row** | right shape, but `CometMapSort.scala` rejects non-scalar map keys, so no |
| GreptimeDB (`bf7b3b28`) | `mito2/.../bulk/part.rs:1097` uses three keys; `query/src/part_sort.rs:496` concatenates first | no |
| Lance (`9ed4cfa1`) | index build and lookup sort index values, row ids and distances; label and list indexes unnest before sorting | none seen |
| InfluxDB (`185688a5`) | `percentile.rs:147` sorts an array it just built; other direct kernel use is test code | none seen |
| delta-rs (`f47512c1`), iceberg-rust (`8fde49e2`) | direct use is test code only | no |
| hudi-rs (`cb6a4e70`) | own row-format helper; other direct uses not traced | none seen |
| LakeSoul (`67831c0c`) | `pk_locator.rs:1170` concatenates first; other uses not traced | none seen |
| Ballista, Parseable, Spice AI | search results only | not traced |

Engines built on DataFusion inherit section 2 for their users' SQL.

## 7. What a pull request can fairly say

- "Sorting a slice of a List or ListView costs as much as sorting the parent's whole child." True, and simple to show with section 5.
- "DataFusion reaches it with `ORDER BY <list column>` over in-memory or IPC batches larger than 8192 rows, and per prefix group in `PartialSortExec` on unbounded inputs." True on 56.0.0 with arrow 60.2.0. Mention that #12742 will shrink the first case for narrow rows.
- Do not say typical DataFusion queries get faster. Do not lead with the 1,024x figure without saying it needs a streaming plan. Do not claim any gain for dictionaries.

## Not checked

- How often real workloads sort by a single list column. I have no usage data and found none.
- DataFusion at `3a99ec2` was read, not built. I compared only the main call sites with 56.0.0.
- The spill path, unnest and PiecewiseMergeJoin were read, not run.
- The effect of #12742 was not run.

## Reproduce

```
export CARGO_BUILD_JOBS=2 CARGO_TARGET_DIR=<scratch dir>
(cd slices && cargo build --release) && $CARGO_TARGET_DIR/release/slices
(cd e2e && cargo build --release) && $CARGO_TARGET_DIR/release/e2e        # optional argument: case-name filter
```

Raw output: `slices-results.md`, `e2e-results.md`, `e2e-plans.txt`, `e2e-results-run2.md`.
