# C - arrow-rs performance-anomaly hunt

Measured 2026-12-24 (UTC). Clone: `/home/user/upstream/apache__arrow-rs-hunt`, SHA `7b381758240021becd5c37aa543eca807419b77a` (2026-12-24 19:45 UTC, arrow 60.3.0). DataFusion read at `3a99ec215857ed0657bd5ad551ca1e653a790785`.

Labels: VERIFIED = measured or fetched this session. INFERRED = from reading code. UNVERIFIED = not checked.

**Bytes are deterministic** (counting global allocator, total bytes requested). **Milliseconds are indicative only**: best of 3 on a shared 4-vCPU machine with load average 12-17.

## Bottom line

| # | Finding | Measured | Reach | Confidence |
|---|---|---|---|---|
| 1 | `sort_to_indices` ranks the whole child / dictionary for every slice (List, ListView, Dictionary) | 91.7x bytes at 128 slices; 6.6x slower than Utf8 per batch on a real Parquet file | single-column sorts | high |
| 2 | `concat` of ListView copies every input's full child, `k*N` output | 57x bytes at 128 slices, output keeps the bloat | ListView users only | high |
| 3 | Extending a run-end encoded array through `MutableArrayData` is quadratic | time x3.8-5.2 per doubling of N | `zip`/`merge`/`merge_n` on REE | medium |
| 4 | `RowConverter` encodes full dense-union children per slice | 59.5x bytes at 128 slices | dense unions, rare | medium |
| 5 | LIKE / comparison with a scalar evaluates the whole dictionary per batch | 2.8x slower than Utf8 on a real Parquet file; far more on huge dictionaries | dictionary columns | medium (design trade-off) |
| 6 | `LargeUtf8 -> BinaryView` cast copies all bytes | 4.0x bytes, about 3x time | small | high on fact, low on impact |

**Recommendation: finding 1.** It is the same bug class maintainers already accepted and fixed in `RowConverter` (#7993/#7996 for lists, #11901 for dictionaries) and in `concat` (#11885/#12008). No issue or PR found covers sort.

Two confirmed problems were **dropped because they are already owned** (IPC ListView and dense union, adriangb), see below.

## Harness

- `/home/user/Oss/oss-engineering/investigations/arrow-rs-hunt/` (`src/main.rs`, one sub-command per case)
- `/home/user/Oss/oss-engineering/investigations/arrow-rs-hunt/parquet-e2e/` (real Parquet file)
- Raw output of every case: `.../arrow-rs-hunt/results/*.md`

```
export CARGO_TARGET_DIR=/home/user/upstream/apache__arrow-rs-hunt/target
cd /home/user/Oss/oss-engineering/investigations/arrow-rs-hunt
cargo build --release -j 2
$CARGO_TARGET_DIR/release/arrow-rs-hunt <sort|partial|concat|ipc|ree|cast|dict|dictpred|fix|row|nulls|all>
cargo build --release -j 2 --manifest-path parquet-e2e/Cargo.toml   # about 14 min on the busy machine
$CARGO_TARGET_DIR/release/parquet-e2e
```

Built with the default stable toolchain at `-j 2`. The clone itself is unmodified.

---

## Finding 1 - sort ranks the whole child or dictionary, not the rows' values

**Location** `arrow-ord/src/sort.rs`: `sort_dictionary` line 550, `sort_list` line 571, `sort_list_view` line 591, all through `child_rank` (line 662). Reached from `sort_to_indices`, `sort`, `sort_limit` and single-column `lexsort_to_indices` (line 971).

**Mechanism** Each function calls `child_rank(array.values(), ..)`, a full sort of the child. `values()` of a sliced List/ListView is the parent's child, and a dictionary keeps all its values however few keys a batch has. `sort_fixed_size_list` has the same shape but is fine: slicing a FixedSizeList slices its child.

**Evidence (VERIFIED, `sort`)** N = 262,144 rows, whole vs k slices:

| type | k=1 bytes | k=8 | k=32 | k=128 | ms k=1 -> k=128 |
|---|---:|---:|---:|---:|---:|
| List<Int64> | 29,360,184 | 6.00x | 23.14x | 91.71x | 76 -> 7,492 |
| ListView<Int64> | 29,360,184 | 6.00x | 23.14x | 91.71x | 96 -> 9,006 |
| Dictionary<Int32,Utf8>, N/2 values | 7,864,376 | 4.27x | 15.47x | 60.27x | 37 -> 3,827 |
| control FixedSizeList | 29,360,184 | 1.00x | 1.00x | 1.00x | 81 -> 39 |
| control Int64 | 6,291,512 | 1.00x | 1.00x | 1.00x | 14 -> 11 |

The ratios are identical at N = 65,536, so cost is linear in k at fixed N.

One 8,192-row batch, dictionary of D values (`partial`):

| D | dict bytes | dict ms | Utf8 same rows ms |
|---:|---:|---:|---:|
| 1,024 | 159,800 | 0.154 | 0.723 |
| 8,192 | 360,504 | 0.616 | 0.715 |
| 65,536 | 1,966,136 | 9.566 | 0.612 |
| 262,144 | 7,471,160 | 39.5 | 0.596 |
| 1,048,576 | 29,491,256 | 367 | 0.611 |

The rank approach is **better** than Utf8 for small dictionaries. Any fix must keep it there.

Real file (`parquet-e2e`): 1,048,576 rows, default writer settings, read in 8,192-row batches, each batch sorted:

| distinct values | Dictionary ms | Utf8 ms |
|---:|---:|---:|
| 1,000 | 40.1 | 150.1 |
| 10,000 | 140.2 | 140.2 |
| 40,000 | 691.8 | 104.9 |

Every batch carries the whole dictionary (up to 40,000 values). 6.6x slower at 40,000.

**Emulated fix (`fix`, N=65,536, k=128)** compacting each slice outside the kernel, then calling the same kernel. Sorted output was equal in every case:

| type | bytes now | bytes fixed | ms now | ms fixed |
|---|---:|---:|---:|---:|
| List | 673,205,248 | 7,660,032 | 2,590 | 11 |
| ListView | 673,205,248 | 7,662,592 | 2,734 | 15 |
| Dictionary | 118,508,544 | 3,590,656 | 1,074 | 12 |

This is an emulation in the harness, not a patch to arrow-rs.

**Downstream**
- DataFusion `PartialSortExec::sort_multiple_prefixes` (`datafusion/physical-plan/src/sorts/partial_sort.rs`) slices the suffix column per prefix group and calls `lexsort_to_indices` per slice. The harness copies that call pattern on one 8,192-row batch: List<Int64> goes from 1.2 ms (1 group) to 1,209 ms (1,024 groups), Dictionary (4,096 values) from 0.33 ms to 360 ms; Int64 and Utf8 controls stay under 0.6 ms. **Limits:** the pattern was reproduced, DataFusion itself was not run; `replace_with_partial_sort` applies only to unbounded (streaming) inputs; the slow path needs a *single* List/Dictionary suffix column.
- DataFusion `SortExec` uses the same kernel (`sort.rs` line 1392, `stream.rs` line 445), but for single-column sorts it first concatenates buffered batches into runs of about 1 MB. That compacts List slices and shares one rank across many batches of a dictionary, so **I expect a much smaller effect there (INFERRED). Do not claim a general DataFusion ORDER BY speedup without measuring it.**
- Direct users of `arrow::compute::sort_to_indices` on batches read from Parquet are affected as in the table above.

**Uniqueness (VERIFIED, WebFetch of github.com search, open and closed)**
- `sort_list slice child_rank`: 0. `sort dictionary rank sliced`: 0. `rank values sort` open issues: 1, unrelated (#12325).
- `sort_to_indices`: 22, `sort_to_indices list`: 3, `rank list`: 11, `sort_dictionary`: 2, `lexsort_to_indices dictionary`: 3. None describes this.
- Page 1 only was read for `sort dictionary large values` (48), `sort list performance` (71), open `sort` (78) and issues titled `sort` (63).
- Commit list of `arrow-ord/src/sort.rs`: nothing related. Open PRs for `arrow-ord`: #12823, #12477.
- Near misses: #7267 (sort first by dictionary column, closed); #980 (sort by dictionary keys, open since 2021); #12823 (packs fixed-width keys in multi-column `lexsort_to_indices`, open, same file, so merge conflicts are possible; a reviewer there floated `rank(values)` for dictionaries); #11407 (merged, `make_comparator` only); datafusion#25522 (closed; its SortExec entry proposes ranking the distinct values).

**Minimal fix**
1. List: rank `values.slice(first_offset, last_offset - first_offset)` and subtract `first_offset`.
2. ListView: the same with min offset / max end over non-empty rows.
3. Dictionary: when the dictionary is much larger than the batch, gather the referenced values and sort those; otherwise keep today's path. `arrow-row/src/lib.rs` lines 202-203 already has such a gate (`DICTIONARY_GATHER_MIN_VALUES` = 32K, `DICTIONARY_GATHER_RATIO` = 4).

Split it: List/ListView first (no heuristic), dictionary second.

**Risks** The sort is unstable, so tie order may change; tests must compare sorted values. The dictionary threshold needs benchmarks on both sides. A ListView whose rows span the whole child gains nothing from step 2. Existing benches cover only small unsliced inputs (`sort_kernel.rs` has a dict bench at 2^12 rows), so new benches must come first, as AGENTS.md asks.

---

## Finding 2 - `concat` of ListView copies each input's whole child

**Location** `arrow-select/src/concat.rs` `concat_list_view` (line 326): `concat(values)` at line 355 on unsliced `l.values()`, `global_offset += l.values().len()` at line 373. The sibling `concat_lists` (line 196) slices first via `list_has_slices`.

**Evidence (VERIFIED, `concat`)** N = 262,144 rows, 1,048,576 visible child values, k slices of one array:

| k | ListView bytes | ListView output child values | List bytes | List output child values |
|---:|---:|---:|---:|---:|
| 2 | 18,874,864 | 2,097,152 | 10,486,432 | 1,048,576 |
| 8 | 69,206,640 | 8,388,608 | 10,487,328 | 1,048,576 |
| 32 | 270,533,808 | 33,554,432 | 10,490,976 | 1,048,576 |
| 128 | 1,075,842,480 | 134,217,728 | 10,505,568 | 1,048,576 |

Output child length is exactly k * N * 4. The bloat stays in the result.

Hash-repartition shape (32 batches of 8,192 rows, `take` into P partitions, `BatchCoalescer`): output child values are 17.4M at P=16 and 67.1M at P=64 against 1.05M visible (64x); the List control stays at 1.05-1.06M.

**Emulated range fix** at k=128, N=65,536: 268,965,296 -> 2,932,144 bytes, 187 -> 0.85 ms, equal output. **It would not fix the repartition case (INFERRED):** rows chosen by a hash span nearly the whole child, so that needs compaction, for example with the new `minify` kernel (#12184) or the cost comparison `interleave` uses for list views.

**Downstream** Any `concat`/`BatchCoalescer` user with ListView columns. DataFusion supports ListView in places but its main paths use List, so impact there is low today. Large inputs should also reach the i32 offset limit early (INFERRED, not run).

**Uniqueness (VERIFIED)** `concat_list_view`: 1 result, #11115 (proposal for a specialised ListView coalescer, closed 2026-09-16, reason not visible; as summarised by the fetch it does not report the full-child copy). `concat list_view`: 8. PRs `concat ListView`: 0 open, 8 closed. Open titles with `ListView`: #12762 and #12182, neither about concat. Open `concat` PRs: 10; #12595 touches `concat_lists`/`concat_maps` offsets in the same file but not ListView.
Adjacent owner: adriangb is actively working on the same problem in IPC and on `minify`. Ask on an issue before starting.

**Fix** Slice each child to its visible range and rebase offsets (empty rows to 0). Optional second step: compact when the range is much larger than the visible size.
**Risks** Overlapping views must stay shared; offsets of zero-size rows can be arbitrary.

---

## Finding 3 - extending run-end encoded arrays is quadratic

**Location** `arrow-data/src/transform/run.rs` `build_extend_arrays`, loop at line 88 (`for i in 0..length`).

**Mechanism** Each `extend(start, len)` scans run ends from index 0 to find `start`. With many extends the total is extends x runs.

**Evidence (VERIFIED, `ree`)** `zip` with a mask alternating every 8 rows, runs of 4. Time is the only metric here, so the scaling is indicative:

| N | REE ms | vs previous N | List control ms |
|---:|---:|---:|---:|
| 8,192 | 1.7 | | 0.04 |
| 16,384 | 6.7 | 3.9x | 0.09 |
| 32,768 | 26.7 | 4.0x | 0.35 |
| 65,536 | 139 | 5.2x | 0.64 |
| 131,072 | 533 | 3.8x | 1.5 |

About 4x per doubling matches the quadratic loop in the code. At 8,192 rows it is 1.7 ms, so it only bites on large batches.

**Downstream** `zip`, and by reading also `merge`, `merge_n` and list kernels over REE children. DataFusion CASE calls `merge`/`merge_n`/`zip` (`physical-expr/src/expressions/case.rs` lines 869, 1360-1369, 1495). REE columns are rare there.

**Uniqueness (VERIFIED)** `build_extend_arrays`: 0. `RunEndEncoded zip`: 7. `RunEndEncoded MutableArrayData`: 19. Issues `run-end encoded performance`: 11. `quadratic`: 32 (page 1 read). None matches. Commit list of `run.rs`: none. #12506 (open) fixes a scan in a different function, `RunEndBuffer::get_physical_indices`. #12852 (open) changes `try_extend` rollback for REE; its file list was not visible, so conflicts are possible.

**Fix** Find the first run with `partition_point(|e| e <= start)` and start there with `prev_end` set from the previous run. **Risk** low; keep the slice-offset handling from #11546.

---

## Finding 4 - `RowConverter` encodes full dense-union children

**Location** `arrow-row/src/lib.rs` line 903-913, `Codec::Union`: `converter.convert_columns(from_ref(child_array))` with no restriction to referenced rows.

**Evidence (VERIFIED, `row`)** N = 262,144: 19,928,151 bytes whole, 4.22x at k=8, 15.28x at k=32, 59.50x at k=128 (11.9 -> 302 ms). Sparse-union control: 1.02x.

**Downstream** Dense unions in sort, group or join keys. Rare; no DataFusion call site was confirmed.
**Uniqueness (VERIFIED)** `RowConverter union slice`: 2, `dense union RowConverter children`: 2 (#8839, #11771, both merged). Neither covers it.
**Fix** Slice each child to the min/max offset used per type id and rebase offsets. **Risk** the per-child ranges need one pass over the type ids. Small audience: better as a side issue than as a first PR.

---

## Finding 5 - scalar LIKE and comparisons evaluate the whole dictionary

**Location** `arrow-string/src/like.rs` `op_scalar` (line 471): predicate over all values, then `take` by key. `arrow-ord/src/cmp.rs` `apply` does the same for scalars.

**Evidence (VERIFIED)** One 8,192-row batch, `%99%1%` (`dictpred`):

| D | LIKE dict ms | LIKE Utf8 ms | eq dict ms | eq Utf8 ms |
|---:|---:|---:|---:|---:|
| 1,024 | 0.021 | 0.108 | 0.007 | 0.007 |
| 8,192 | 0.118 | 0.106 | 0.013 | 0.007 |
| 65,536 | 1.095 | 0.104 | 0.063 | 0.007 |
| 1,048,576 | 38.2 | 0.104 | 0.950 | 0.007 |

Real Parquet file, all batches: 62.6 ms vs 22.6 ms as Utf8 at 40,000 distinct (2.8x slower); 3.6 vs 20.6 at 1,000 (dictionary wins).

**Why only medium** Evaluating values once is a deliberate and good design for normal dictionaries. The fix is a heuristic for sparse batches. Rich-T-kid is active here: #12127 (expansion of the same scalar results) was closed after end-to-end benchmarks showed no meaningful win.
**Uniqueness (VERIFIED)** `like scalar dictionary values`: 36 (page 1), `filter dictionary predicate large dictionary small batch`: 19, issues `dictionary values proportional rows`: 5, `like dictionary`: 727 (page 1 only). None matches. `like.rs` commits: none related.
**Fix** Above a size gate, mark referenced values and evaluate only those, or `take` first.

---

## Finding 6 - redundant copies in two casts

**Location** `arrow-cast/src/cast/mod.rs` line 1446, `(LargeUtf8, BinaryView)`: goes through an iterator and a `Vec`. Also `arrow-cast/src/cast/binary.rs` lines 57 and 92 (FixedSizeBinary to Binary / BinaryView, value by value).

**Evidence (VERIFIED, `cast`)** N = 262,144 strings of 26 bytes:

| cast | bytes | ms |
|---|---:|---:|
| LargeUtf8 -> BinaryView | 16,762,216 | 4.15 |
| Utf8 -> BinaryView (control) | 4,194,624 | 1.34 |
| LargeUtf8 -> Utf8View (control) | 4,194,624 | 1.31 |

FixedSizeBinary(16) -> Binary allocates 5,243,148 bytes where offsets alone need about 1.05 MB; no zero-copy version was timed.
**Uniqueness (VERIFIED)** `LargeUtf8 BinaryView cast`: 14, `cast FixedSizeBinary Binary copy`: 4. None matches.
**Fix** Build a `StringViewArray` from the source and call `to_binary_view()`. Small and safe, but modest value; weak on its own given maintainers' review load. Zero-copy keeps the source buffer alive, as the sibling casts already do.

---

## Confirmed but already owned (not counted)

| Problem | Measured here | Owner |
|---|---|---|
| IPC writer writes a sliced ListView's full child | 25.8x stream bytes at 32 slices | #12182, PR #12185 (draft), adriangb |
| IPC writer writes a sliced dense union's full children | 25.5x at 32 slices | #12183, PR #12186 (draft), adriangb |
| base64 | not measured here | #11082 |
| View data buffers written whole by IPC | not measured | #7185, PR #12039 (draft) |

## Confirmed scaling, not counted as findings

- `cast` Dictionary -> Dictionary with view values, and `length()` on dictionaries: 128x bytes at 128 slices. The output is a dictionary over the same values, so this is arguably by contract.
- `regexp_is_match_scalar` (`arrow-string/src/regexp.rs` line 157) runs the regex on null rows. With 128-byte payloads hidden under 90% / 99% nulls it takes 3.1 ms at any null rate, while the array version falls to 0.92 / 0.41 ms. Null slots are normally empty strings, so the usual cost is far lower (INFERRED). Related class: #11082.

## Leads from reading only (UNVERIFIED, not measured)

- `parquet/src/arrow/arrow_writer/levels.rs` `LevelInfoBuilder`: a list whose child is REE or a nested dictionary has its full parent child expanded per slice.
- `arrow-string/src/substring.rs`: view substring copies bytes instead of making views.
- `cast_list_view_to_list`: capacity from the full child length.

## Checked and fine

- Measured flat: sort of FixedSizeList and primitives; `concat` of List; IPC of List and sparse union; RowConverter of sparse union; `cast` Dictionary<Utf8> -> Utf8.
- By reading only: string validation in `try_from_binary`; List/Map/ListView/REE casts in arrow-cast; `substring_by_char`; `concat_elements`; `take`, `filter`, `interleave`, `nullif`, `union_extract`; `concat_maps`, `concat_run_arrays`, `concat_bytes`; IPC of primitives, Boolean, bytes, Map, FixedSizeList, REE; RowConverter for List/ListView/Map/REE/Dictionary; arrow-json encoders; parquet byte-array encoder (dictionary cache is gated).
- Not reviewed: arrow-csv, arrow-avro, arrow-flight encode, parquet-variant-compute, `coalesce/byte_view.rs`, `partition.rs`, view `gc`.

## Contribution climate (VERIFIED, #11808)

Maintainers describe an overwhelming PR queue, close drive-by AI PRs, prefer regular contributors, and cite a limit of 3 open PRs per contributor. So: one well-evidenced issue for finding 1, linked to #7993 and #11901, then benchmarks, then a small List/ListView PR. Do not file all six at once.

## Search limits

GitHub search pages were read through WebFetch, which summarises, and only page 1 for long result lists. Absence of a match is strong but not proof; repeat the searches right before filing.
