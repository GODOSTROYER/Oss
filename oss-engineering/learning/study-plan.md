# Study plan: understanding arrow-rs well enough to defend a performance change

Written 2026-12-25 (UTC). For the owner. Nothing here needs any public action.

**Goal.** You can explain every line of a performance change in arrow-rs, say which inputs it makes slower, and answer review questions without help. arrow-rs asks for this directly: submit only if you can debug and own the change yourself (`CONTRIBUTING.md`, section "AI Generated Submissions").

**How to use it.** Do the topics in order. For each one: read, answer the questions aloud or on paper without looking, then do the exercise. If you cannot answer a question, do not move on. The companion file `performance-method.md` in this folder covers how to measure.

## 0. Setup

| Item | Value |
|---|---|
| arrow-rs code for reading | [apache/arrow-rs](https://github.com/apache/arrow-rs), commit `11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a` (main, 2026-12-25). Read-only. Paths below are relative to it. |
| DataFusion code | [apache/datafusion](https://github.com/apache/datafusion), commit `3a99ec215857ed0657bd5ad551ca1e653a790785`. Read-only. |
| Calcite code | [apache/calcite](https://github.com/apache/calcite), commit `febe25f6ead891eb735466d10a4164e608762980`. Read-only. |
| Rust toolchain | 1.100.1, set by `rust-toolchain.toml` in arrow-rs |

- Line numbers are correct only at these commits. If a line does not match, search for the function name.
- For exercises, run `git clone https://github.com/apache/arrow-rs.git ~/arrow-lab` and `git -C ~/arrow-lab switch --detach 11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a`. See [the pins](../repositories/pins.md) for both benchmark worktrees.
- For small experiments, make a separate crate with path dependencies on `arrow-array`, `arrow-buffer`, `arrow-schema`, `arrow-select`, `arrow-ord` and `arrow-row` in that copy. It compiles much less than the whole workspace.

**Labels.** Statements about code were read in the code at these commits (verified). Anything else is marked "inferred" or "assumption". Appendix A lists the exercise results that were actually run.

### The order, and why

| # | Topic | You need it for |
|---|---|---|
| 1 | Buffers | Everything else |
| 2 | Array layout and slicing | The cause of redundant work |
| 3 | Sort and rank | The two sort kernels |
| 4 | Comparators, lexsort, row format | "Why not do it another way?" questions |
| 5 | take, filter, concat, coalesce, minify | The follow-ups, and "call minify first" questions |
| 6 | Benchmarks and project rules | Presenting any performance change |
| 7 | Parquet byte-array reader | Reviewing Parquet work |
| 8 | DataFusion sort operators | Saying honestly who benefits |
| 9 | Calcite top-down planner | The complementary track only |

Topics 1 to 3 and 6 are the minimum before the first change is discussed with anyone.

---

## 1. Buffers (`arrow-buffer`)

**Read**

| Path | Look for |
|---|---|
| `arrow-buffer/src/buffer/immutable.rs:70` | `Buffer`: a shared allocation (`Arc<Bytes>`), a pointer and a length. Slicing and cloning do not copy. |
| `arrow-buffer/src/buffer/mutable.rs:109` | `MutableBuffer`: how growth works |
| `arrow-buffer/src/buffer/scalar.rs:53` | `ScalarBuffer<T>`: a typed view of a `Buffer` |
| `arrow-buffer/src/buffer/offset.rs:46` | `OffsetBuffer`: always one more entry than rows, never empty, does not have to start at 0 |
| `arrow-buffer/src/buffer/null.rs:22`, `boolean.rs:87` | Null bits have a **bit** offset; the null count is cached |
| `arrow-buffer/src/buffer/run.rs:84` | `RunEndBuffer`: keeps a logical offset and length over unchanged run ends |

**Questions**

1. You slice 4 values out of an `Int32Array` of 1,024. How many bytes stay allocated, and why?
2. Why does code that uses `offsets[i]` as an index into a freshly built child break when the array was sliced?
3. Why is slicing a null bitmap not simply a pointer move?

**Exercise.** Build an `Int32Array` of 1,024 values and slice it to 4. Print `get_buffer_memory_size()` for the slice and for `minify(&slice)`. Then show that the slice and the parent share an allocation by comparing `values().inner().data_ptr()`.

---

## 2. Array layout and slicing (`arrow-array`)

This is the most important topic. Many performance bugs in this area have one cause: a kernel works on `array.values()` and forgets that it may be the parent's whole child.

| Type | `slice` is at | What is sliced | What you still see through the slice |
|---|---|---|---|
| Primitive | `arrow-array/src/array/primitive_array.rs:852` | values, nulls | only the slice |
| Boolean | `boolean_array.rs:143` | bit offset, nulls | only the slice |
| Utf8, Binary | `byte_array.rs:407` | offsets, nulls | **all parent bytes** in `value_data()` |
| Utf8View, BinaryView | `byte_view_array.rs:458` | views, nulls | **all data buffers** |
| List, LargeList | `list_array.rs:415` | offsets, nulls | **the whole child** |
| ListView | `list_view_array.rs:387` | offsets, sizes, nulls | **the whole child** |
| Map | `map_array.rs:327` | offsets, nulls | **all entries** |
| FixedSizeList | `fixed_size_list_array.rs:392` | child **and** nulls | only the slice |
| Dictionary | `dictionary_array.rs:404` | keys | **all dictionary values** |
| Struct | `struct_array.rs:336` | every field, nulls | only the slice |
| RunEndEncoded | `run_array.rs:451` | logical offset and length | **all run values** through `values()`; `values_slice()` gives only the used ones |
| Union, sparse | `union_array.rs:323` | type ids, every child | only the slice |
| Union, dense | `union_array.rs:323` | type ids, offsets | **all children** |

(All files are in `arrow-array/src/array/`.)

**The rule behind the table.** If row `i` finds its child values by arithmetic on `i`, the child is sliced. If it goes through a stored offset, key or run end, the child is kept whole.

**List and ListView are not the same problem.**

- List: offsets never decrease. The visible child range is `offsets[0]..offsets[len]`. Finding it takes constant time.
- ListView: every row has its own offset and size, in any order, and rows may overlap or leave gaps. Finding the range needs a pass over the rows. The range can span the whole child even when few values are used.

**A null row may still cover child values.** The format permits it. Code that looks only at offsets will process those hidden values.

**Questions**

1. Which types keep a reference to everything when you slice 1 row out of 1 million?
2. Why does `sort_fixed_size_list` not have the problem that `sort_list` has?
3. Give a ListView of 2 rows whose visible range is the whole child although it uses only 2 values.

**Exercise.** Reproduce the last column of the table. Build each type with 1,000 rows, take `slice(10, 5)`, and print the child length or byte length. Predict each number before you run it. Expected values are in Appendix A.

---

## 3. Sort and rank (`arrow-ord`)

**Read `arrow-ord/src/sort.rs` in this order**

| Line | Function | Point to understand |
|---|---|---|
| 263 | `sort_to_indices` | Dispatch by type. Every type first goes through `partition_validity` (180). |
| 327 | `sort_primitive` | Sorts `(index, value)` pairs. The value travels with the index. |
| 341 | `sort_bytes` | Uses a 4-byte prefix to avoid most full comparisons |
| 564, 584, 606 | `sort_list`, `sort_list_view`, `sort_fixed_size_list` | Rank the child, then compare slices of ranks |
| 542 | `sort_dictionary` | Ranks the dictionary values, then sorts keys by rank |
| 626 | `sort_impl` | Applies direction, limit and null placement |
| 662 | `child_rank` | Why `nulls_first` is flipped when the parent sorts descending |
| 779 | `sort_run_inner` | Already restricts work to the physical range of the slice |

Then read `arrow-ord/src/rank.rs`. `rank` gives each value its sort position; equal values get the same, highest, rank. `can_rank` accepts primitives, booleans, bytes and byte views only.

**Why the change preserves ordering.** Compare [version 4](../implementation/arrow-rs-sort-sliced/0002-fix.diff) with the [design](../investigations/arrow-rs-sort-sliced/DESIGN.md) and [briefing](arrow-rs-sort-sliced-briefing.md). Work through these three steps.

1. Today, line 571 ranks `array.values()`. For a slice that is the parent's whole child, so the cost depends on the parent and not on the slice.
2. The comparison uses ranks only for "less, equal, greater". Ranking a subset gives different numbers but the same order and the same equalities.
3. Rank the child span and rebase each nonempty row. A zero-size ListView row can point outside the span. Give it an empty rank slice directly.

**What the change does not fix.** Say this before a reviewer does:

- A ListView made by `take` or `filter` can point sparsely at the whole child. Its range is then the whole child. No gain.
- Values hidden under null rows inside the range are still ranked.
- Dictionary is a different trade-off and a separate change. Ranking a small dictionary is faster than comparing strings. In the local measurement for one 8,192-row batch, a 1,024-value dictionary took 0.154 ms against 0.723 ms for plain Utf8, and a 65,536-value dictionary took 9.566 ms against 0.612 ms (`../research/raw/C-arrow-rs-hunt.md`; shared machine, times indicative).

**Questions**

1. Ranks of `[5,2,5,2,3]` are `[5,2,5,2,3]`. What are the ranks of only its last three elements? Why is it safe that they differ?
2. With `descending: true, nulls_first: true`, what does `child_rank` pass for `nulls_first`, and what goes wrong without that?
3. All these sorts are unstable. What may differ between the old and new output, and what may not? How would a test check that?
4. For an unsliced ListView, what extra work does the change add?

**Exercises**

1. Read before you run: `../investigations/arrow-rs-hunt/results/sort.md`. For 262,144 rows cut into 128 slices, List allocates 91.71 times the bytes of one whole sort, FixedSizeList 1.00 times. Explain the 91.71 by hand from the vectors allocated in `child_rank`, `rank` and `sort_list`. Which part of the memory grows with the number of slices and which does not? (Answer in Appendix A.)
2. In your own copy, write the List part of the change yourself from the three-step argument, without opening any prepared code. A local prototype is in `../investigations/arrow-rs-sort-sliced/downstream/arrow-ord-toggle/src/sort.rs`; compare with it only afterwards. This is the best check that you own the change.
3. Write one test that would fail if someone forgot to subtract the start of the range.

---

## 4. Comparators, lexsort and the row format

**Read**

| Path | Look for |
|---|---|
| `arrow-cmp/src/lib.rs:59`, `:527` | `DynComparator` is a boxed closure on two row numbers; `make_comparator` builds one per type |
| `arrow-cmp/src/lib.rs:203`, `:293`, `:355` | How dictionaries, lists and list views are compared without ranking |
| `arrow-ord/src/sort.rs:962` | `lexsort_to_indices`: one sortable column goes to `sort_to_indices`; a small limit (at most a tenth of the rows) uses a heap; 2 to 5 columns use a fixed-size comparator |
| `arrow-row/src/lib.rs:5` to `165` | Module documentation: turn each row into bytes that sort with a plain byte comparison |
| `arrow-row/src/lib.rs:202` | Two constants that decide when a large dictionary is gathered first |
| `arrow-row/src/lib.rs:630`, `:795` | `compute_list_view_bounds` and `Codec::encoder`: the row format already limits List and ListView to the visible range |

**Precedents to know.** Both are merged, and both fixed the same kind of waste:

- [#7996](https://github.com/apache/arrow-rs/pull/7996): encode only the visible list values in `RowConverter`. The reviewer asked for tests, or a benchmark, so that nobody would undo the fix by accident.
- [#12043](https://github.com/apache/arrow-rs/pull/12043), for issue [#11901](https://github.com/apache/arrow-rs/issues/11901): gather only the referenced dictionary values when the dictionary has at least 32,768 values and at least 4 times as many values as the batch has rows. The author called the guard "deliberately conservative".

**Questions**

1. Three ways to sort lists are: rank the child, use a dynamic comparator, or convert to rows. When does each win? (See options A to C in `DESIGN.md`. Relative speed is not measured there; it is reasoned.)
2. Why does the row format store signed integers big-endian with the sign bit flipped?
3. `Codec::encoder` handles sliced lists but converts all children of a dense union (`arrow-row/src/lib.rs:903`). Which row of the topic 2 table explains this?

**Exercise.** Convert the Int32 column `[-1, 1, null]` and the Utf8 column `["ab", "", "abcdefghi"]` with one `RowConverter`. Print the bytes of each row. Label every byte using the module documentation, then check the order by hand. Expected bytes are in Appendix A.

---

## 5. Selection kernels (`arrow-select`)

**Read**

| Path | Look for |
|---|---|
| `arrow-select/src/take.rs:77`, `:1300`, `:1474`, `:1805` | `take_list` copies child ranges. `take_list_view` and `take_dict` copy only offsets or keys and keep the whole child or dictionary. |
| `arrow-select/src/filter.rs:31`, `:365`, `:1305` | A selectivity threshold of 0.8 chooses between copying ranges and copying single rows. `filter_list_view` keeps the whole child. |
| `arrow-select/src/concat.rs:196`, `:326` | `concat_lists` trims sliced children; `concat_list_view` does not |
| `arrow-select/src/coalesce.rs:211`, `:1017`; constants from `:91` | For many types `BatchCoalescer` copies rows straight into the output instead of filter-then-concat. Types without their own implementation (`GenericInProgressArray`) are still buffered and concatenated. Note how each threshold is explained in comments. |
| `arrow-select/src/minify.rs:105`, `:237`, `:997` | `minify` returns a logically equal array that holds only the referenced data. It copies mainly when the allocation is larger than needed; its doc comment lists the exceptions (small view buffers, null rows with hidden values). |
| `arrow-data/src/transform/mod.rs:128`, `transform/run.rs:80` | `MutableArrayData`, the general copy path. For run-end arrays, every `extend` scans the run ends from the first one. |

**`minify` matters to you.** It was merged in [#12184](https://github.com/apache/arrow-rs/pull/12184) on 2026-12-23. A reviewer can answer many "sliced input is slow" reports with "call `minify` first". For the sort change, prepare your answer. One possible line of argument (inferred, check it by measurement): `minify` copies the child before the sort, while limiting the range copies nothing, and callers should not need to know about the problem.

**Open problems found locally in this area.** All four are present in the code at the pinned commit. Check again before relying on them.

| Problem | Where | Local evidence |
|---|---|---|
| Dictionary sort ranks all values | `arrow-ord/src/sort.rs:542` | 60.27x bytes at 128 slices |
| ListView concat copies full children | `arrow-select/src/concat.rs:326` | Output child 134,217,728 bytes against 1,048,576 for List |
| Run-end extend is quadratic | `arrow-data/src/transform/run.rs:80` | About 4x time per doubling of rows |
| Dense union row conversion | `arrow-row/src/lib.rs:903` | 59.50x bytes |

Source for the evidence: `../research/raw/C-arrow-rs-hunt.md`, measured at an older commit (`7b381758`).

**Questions**

1. `take` two rows from a List and from an equal ListView. How long is each output child? Which one costs more to sort afterwards?
2. When is keeping the whole child the better choice?
3. What does `minify` not do to a dictionary with duplicate values?

**Exercises**

1. Build a List with 1,000 rows of 4 values and the same data as a ListView. Cut each into 10 slices, `concat` them, and compare the output child lengths.
2. Run `minify` on the result of `take` on the ListView and check the child length.
3. Read `build_extend_arrays` in `transform/run.rs`. Write down how a binary search for the start position would change its cost, and which existing tests would have to pass.

---

## 6. Benchmarks and project rules

**Read**

| Path | Look for |
|---|---|
| `CONTRIBUTING.md:306` to `349` | Performance section |
| `AGENTS.md:59` to `65` | Unsafe and performance rules |
| `CONTRIBUTING.md`, "AI Generated Submissions" | Disclosure and ownership |
| `arrow/benches/sort_kernel.rs` | Which types are covered. At the pinned commit there is **no List and no sliced case**. Dictionary cases are at 175 to 183. A local, unpublished diff that adds sliced lists is in `../investigations/arrow-rs-sort-sliced/bench/`. |
| `arrow/benches/lexsort.rs`, `row_format.rs:488` to `518` | List columns, and sliced list cases to copy the style from |
| `arrow/src/util/bench_util.rs` | Data generators, for example `create_primitive_list_array` (580) and `create_primitive_list_view_array` (617). They use fixed seeds. |
| `parquet/benches/arrow_reader.rs`, `parquet/benches/dictionary_skip.rs` | How the Parquet side builds inputs |

**What a performance pull request should contain** (from the two files above)

- [ ] The name of the benchmark(s) it targets
- [ ] Which part of the change produces the gain, for example shown by removing it
- [ ] Well-predicted input (constant lengths, all valid) **and** poorly predicted input (random)
- [ ] The inputs that get slower, and whether real workloads hit them
- [ ] A results summary, for example from `critcmp`
- [ ] New benchmarks as the first commit, so the change can be compared with it
- [ ] The smallest change that keeps the gain; nothing tuned to the benchmark's data
- [ ] AI use disclosed, with a summary of what was generated
- [ ] No more than 3 open non-draft pull requests from you (the limit for users without write access)

**Commands.** The sort benchmarks need the `test_utils` feature (`arrow/Cargo.toml:202`).

```bash
# in your own copy
cargo bench -p arrow --features test_utils --bench sort_kernel -- "dict" --save-baseline main
cargo bench -p arrow --features test_utils --bench sort_kernel -- "dict" --baseline main
```

The text after `--` is a regular expression on benchmark names; `"dict"` matches two benchmarks here. The first run compiles a lot of code. (The command form was seen working in this workspace; the two baseline runs of this exercise were not carried out.)

For a real comparison between two branches, use the interleaved runner `../benchmarks/scripts/interleaved.py` and `summarize.py`. `performance-method.md` explains why.

**Questions**

1. What is the difference between `--save-baseline main` and `--baseline main`? Which one overwrites?
2. Why must the benchmark commit come first?
3. Why can branchless code win on random input and lose on constant input?

**Exercise: the null control.** Run the two commands above without changing any code. Write down what criterion says about "change". Any difference is noise from your machine. You need that number before you may claim a gain.

---

## 7. Parquet reader: dictionary and byte-array paths

**Read** (all under `parquet/src/arrow/`)

| Path | Look for |
|---|---|
| `array_reader/builder.rs:528` to `558` | Which reader is chosen for Dictionary, view and plain byte types |
| `array_reader/byte_array.rs:197` | `set_dict` decodes the **whole** dictionary page into an `OffsetBuffer`, however few rows are read |
| `array_reader/byte_array.rs:371` | `ByteArrayDecoderPlain::read`: reserve, copy each value, then validate UTF-8 once over the result |
| `buffer/offset_buffer.rs` | `try_push`, `extend_from_dictionary` (a second copy, from dictionary to output), `check_valid_utf8` |
| `array_reader/byte_array_dictionary.rs`, `buffer/dictionary_buffer.rs` | Keeping keys, and falling back to values |
| `array_reader/byte_view_array.rs`, near 157 | The view reader builds a view per entry. For plain and dictionary pages it keeps the page and does not copy long values; values of 12 bytes or less are stored inside the view. |

**Questions**

1. How often is a dictionary-encoded string copied between the decompressed page and the output array? How does this differ for views?
2. Why does `try_push` check only the first byte of each value, and why is that enough together with `check_valid_utf8`?
3. If UTF-8 validation were delayed until a value is used, which files that fail today would read without error? Who should decide whether that is acceptable?

**Exercise.** Read `../research/dossiers/arrow-rs-parquet-dict.md`, stop before its recommendation and write your own. Then read `arrow-rs-parquet-dict.verify.md`. It shows that the recommended option made full scans of small binary values 15 to 16% slower. Write down which benchmark would have shown this earlier.

This is a reading topic only. The reporter of issue #11303 wrote "Happy to work on this" there (`arrow-rs-parquet-dict.verify.md`, section a).

---

## 8. DataFusion sort operators

**Policy first.** DataFusion does not accept work from agents "operating without meaningful, task-specific human supervision", and says the author should have personally read the entire pull request and understand its core ideas end to end ([AI policy](https://datafusion.apache.org/contributor-guide/ai-policy.html)). Study here freely. Any contribution is your own work.

**Read** (all under `datafusion/physical-plan/src/`)

| Path | Look for |
|---|---|
| `sorts/sort.rs:133` to `250` | The comment on `ExternalSorter`: buffer, sort, spill, merge |
| `sorts/sort.rs:707` | `in_mem_sort_stream`. One batch: sort it. Below `sort_in_place_threshold_bytes` (default 1 MiB): **concatenate, then sort once**. Above it: sort runs, then merge. |
| `sorts/sort.rs:1382`, `sorts/stream.rs:445` | Where arrow's `lexsort_to_indices` is called |
| `sorts/stream.rs:159` | `RowCursorStream`: the merge uses the row format |
| `sorts/partial_sort.rs:832` | `sort_multiple_prefixes`: one `lexsort_to_indices` call per prefix group |
| `topk/mod.rs:100` | `TopK` for `ORDER BY ... LIMIT` |

**Why this matters for the Arrow change.** The initial hunt modeled prefix groups in Arrow.
A [later downstream experiment](../investigations/arrow-rs-sort-sliced/downstream/REPORT.md)
ran DataFusion 56.0.0 with an instrumented Arrow build. It observed repeated child ranking
for a single list key without a limit on large in-memory or IPC batches. `SortExec` sometimes
concatenates first, removing the unused child values. `PartialSortExec` can sort many
small slices per batch for unbounded inputs. Those observations establish a call path.
The prevalence and overall query speedup remain unknown.

**Questions**

1. When does `SortExec` sort sliced batches and when does it sort freshly concatenated ones?
2. Why are single-column runs merged into larger runs but multi-column runs are not? (The comment in `in_mem_sort_stream` answers this.)
3. In `sort_multiple_prefixes`, what does `gather_sort_columns` return: a slice or a copy? Find the line that decides it.

**Exercise.** On paper, follow a 64-batch input with one `List<Int64>` sort key through `SortExec`. Mark every place where a child array is copied, sliced or ranked. Then do the same for `PartialSortExec` with 100 prefix groups per batch.

---

## 9. Calcite: the top-down driver of the Volcano planner

Only for the complementary track, CALCITE-7903. Read `../research/dossiers/calcite-7903.md` first, then `calcite-7903.verify.md`. Where they differ, the second is right.

**Vocabulary**

| Word | Meaning |
|---|---|
| `RelSet` | All equivalent expressions for one part of the query |
| `RelSubset` | Members of a set with the same traits, for example the same sort order |
| Trait | A physical property. Sort order is a "collation". |
| Enforcer | An operator added to provide a trait, such as a Sort |
| Pass through | Parent asks the child for a trait |
| Derive | Child offers a trait to the parent |

**Read** (under `core/src/main/java/org/apache/calcite/`)

| Path | Look for |
|---|---|
| `rel/PhysicalNode.java` | The contract for pass-through and derive |
| `plan/volcano/TopDownRuleDriver.java:65`, `:79` | The task stack and `passThroughCache` |
| same file, `:327`, `:571`, `:854`, `:882` | `OptimizeGroup`, `getOptimizeInputTask`, `DeriveTrait`, `derive` |
| `plan/volcano/RelSet.java:193` | `addConverters` creates an enforcer for each pair of delivered and required orders |
| `adapter/enumerable/EnumerableConvention.java:56` | `enforce` always builds a sort, even if the input is already sorted another way |
| `adapter/enumerable/EnumerableMergeJoin.java:312`, `:354` | `deriveTraits`; the mode is `BOTH`, so both inputs offer orders |
| `plan/volcano/VolcanoCost.java:100` | Costs are compared by **row count only** |

**The two causes, in short.** (A) A sort is added between every pair of orders. (B) An order that was only requested is later treated as delivered and is derived again. On a 4-table chain the planner registers 80,812 expressions; with A 23,714; with B 3,374; with both 2,687 (`calcite-7903.verify.md`, section b). The problem needs two settings that are off by default.

**Questions**

1. How can a requested order come to look like a delivered one?
2. What does `subset.disableEnforcing()` in `derive` prevent? It came from CALCITE-4097 and is the closest precedent.
3. Which kind of third-party convention could lose a good plan under option B? (See "Attempt to break option B" in the verify file.)

**Exercise.** Use `../investigations/calcite-7903/README.md` to run the 4-table case on unmodified `main`. Compare your count with 80,812; it should match exactly. Then run it with `COMMUTE=false`. The skeptic measured 2,999.

**Timing.** The release manager proposed on 2026-12-23 to freeze main on 12/26 for 1.43.0. The skeptic's advice is to open no planner pull request before that release is out.

---

## 10. Reading list

"Opened" means the page loaded on 2026-12-25. It does not mean every page was read in full.

| Priority | Source | Use it for | Status |
|---|---|---|---|
| 1 | [Arrow columnar format](https://arrow.apache.org/docs/format/Columnar.html) | The specification. Read all layouts; List, ListView and Run-End Encoded twice. | Opened |
| 1 | [arrow-rs CONTRIBUTING.md](https://raw.githubusercontent.com/apache/arrow-rs/main/CONTRIBUTING.md) and [AGENTS.md](https://raw.githubusercontent.com/apache/arrow-rs/main/AGENTS.md) | Rules. Read again before each pull request; they change. | Opened |
| 1 | [Arrow contributing overview](https://arrow.apache.org/docs/dev/developers/overview.html) | AI rules for all Arrow projects | Opened |
| 1 | [Multi-column sorts in Arrow Rust, part 1](https://arrow.apache.org/blog/2022/11/07/multi-column-sorts-in-arrow-rust-part-1/) and [part 2](https://arrow.apache.org/blog/2022/11/07/multi-column-sorts-in-arrow-rust-part-2/) | Why the row format exists | Opened |
| 2 | [Arrow introduction](https://arrow.apache.org/docs/format/Intro.html) | Diagrams, if the specification is too dense | Opened |
| 2 | API docs: [arrow](https://docs.rs/arrow/latest/arrow/), [arrow_row](https://docs.rs/arrow-row/latest/arrow_row/), [sort_to_indices](https://docs.rs/arrow-ord/latest/arrow_ord/sort/fn.sort_to_indices.html), [rank](https://docs.rs/arrow-ord/latest/arrow_ord/rank/fn.rank.html), [arrow_select](https://docs.rs/arrow-select/latest/arrow_select/), [arrow_buffer](https://docs.rs/arrow-buffer/latest/arrow_buffer/), [parquet](https://docs.rs/parquet/latest/parquet/) | Reference. These show the latest release, not your pinned commit. | Opened |
| 2 | Criterion: [command-line options](https://criterion-rs.github.io/book/user_guide/command_line_options.html), [analysis process](https://criterion-rs.github.io/book/analysis.html) | Baselines and what "change" means | Opened |
| 2 | Rust Performance Book: [benchmarking](https://nnethercote.github.io/perf-book/benchmarking.html), [profiling](https://nnethercote.github.io/perf-book/profiling.html) | General practice | Opened |
| 2 | [`black_box`](https://doc.rust-lang.org/std/hint/fn.black_box.html) | What it does and does not guarantee | Opened |
| 3 | [Parquet encodings](https://parquet.apache.org/docs/file-format/data-pages/encodings/) | PLAIN and dictionary pages, before topic 7 | Opened |
| 3 | [Querying Parquet with millisecond latency](https://arrow.apache.org/blog/2022/12/26/querying-parquet-with-millisecond-latency/) | Background for topic 7 | Opened |
| 3 | [mallopt(3)](https://man7.org/linux/man-pages/man3/mallopt.3.html), [perf record](https://man7.org/linux/man-pages/man1/perf-record.1.html), [Cachegrind manual](https://valgrind.org/docs/manual/cg-manual.html) | Used in `performance-method.md` | Opened |
| 3 | [The Rustonomicon](https://doc.rust-lang.org/nomicon/) | Before reviewing any `unsafe` | Opened |
| 3 | [DataFusion contributor guide](https://datafusion.apache.org/contributor-guide/index.html), [AI policy](https://datafusion.apache.org/contributor-guide/ai-policy.html) | Topic 8 | Opened |
| 3 | [Calcite docs](https://calcite.apache.org/docs/), [PhysicalNode API](https://calcite.apache.org/javadocAggregate/org/apache/calcite/rel/PhysicalNode.html) | Topic 9 | Opened |
| 3 | [CALCITE-7903](https://issues.apache.org/jira/browse/CALCITE-7903), [CALCITE-3896](https://issues.apache.org/jira/browse/CALCITE-3896) | The issue, and the original top-down design | The address answers, but the text loads by script. Open it in a browser. |
| 4 | [Paper cited by the filter kernel](https://dl.acm.org/doi/abs/10.1145/3465998.3466009) | Origin of the 0.8 threshold | Not opened: the site refuses automated access. The link is from `arrow-select/src/filter.rs`. |

---

## 11. Am I ready? A final check

Do this without notes before the first change is discussed in public.

- [ ] I can draw the memory of a sliced List and a sliced ListView.
- [ ] I can explain why ranking a subset gives the same order.
- [ ] I wrote a version of the change myself and it passes the tests.
- [ ] I can name the inputs that do not get faster, and any that may get slower.
- [ ] I can answer "why not call `minify` first?" with a measurement.
- [ ] I can answer "who hits this?" without claiming more than was measured.
- [ ] I know the noise of my machine from a null control.
- [ ] I can say which parts were written with AI help.
- [ ] I have re-read `CONTRIBUTING.md` and `AGENTS.md` this week.

---

## Appendix A. Expected exercise results

Run on 2026-12-25 at the pinned arrow-rs commit with a small separate crate. The values are exact counts, not timings.

**Topic 2.** 1,000 rows, then `slice(10, 5)`. Lists have 4 values per row; each string has 4 bytes; each run covers 4 rows, so that array has 4,000 rows; the dense union has two children of 500.

| Type | Result | Without slicing |
|---|---:|---:|
| List, `values().len()` | 4,000 | 4,000 |
| ListView, `values().len()` | 4,000 | 4,000 |
| FixedSizeList, `values().len()` | 20 | 4,000 |
| Utf8, `value_data().len()` | 4,000 | 4,000 |
| Dictionary, `values().len()` | 1,000 | 1,000 |
| Struct, `column(0).len()` | 5 | - |
| RunEndEncoded, `values().len()` | 1,000 | 1,000 |
| RunEndEncoded, `values_slice().len()` | 2 | 1,000 |
| Union dense, `child(0).len()` | 500 | 500 |
| Union sparse, `child(0).len()` | 5 | 1,000 |

**Topic 1.** Slice of 4 `Int32` out of 1,024: 4,096 bytes; after `minify`: 64 bytes. The slice shares the parent's allocation.

**Topic 3, question 1.** The ranks of `[5,2,3]` are `[3,1,2]`.

**Topic 3, exercise 1.** `C` = 1,048,576 child values, `N` = 262,144 rows, `k` = 128 slices.

- Ranking allocates 20 bytes per child value: a 16-byte `(value, index)` pair and a 4-byte rank. This is repeated for every slice.
- The rows cost 32 bytes each: 4 for the index list, 24 for the `(index, slice)` pair, 4 for the output. This does not grow with `k`.
- One sort: `20C + 32N` = 29,360,128 bytes. The harness measured 29,360,184.
- 128 slices: `128 * 20C + 32N` = 2,692,743,168 bytes. The harness measured 2,692,750,336.
- Ratio: 91.71. The per-item sizes are read from the code; the totals agree with the measurement to within a few kilobytes.

**Topic 4.** Row bytes:

```text
(-1, "ab")        [1, 127,255,255,255,  2, 97,98,0,0,0,0,0,0, 2]
(1, "")           [1, 128,0,0,1,  1]
(null, 9 chars)   [0, 0,0,0,0,  2, 97..104, 255, 105,0,0,0,0,0,0,0, 1]
```

**Topic 5.** `take` of 2 rows: List child 8 values, ListView child 4,000. `filter` to 2 rows on the ListView: 4,000. `minify` of the ListView result: 8. `concat` of 10 slices: List child 4,000, ListView child 40,000.

Checked on 2026-12-25 against the workspace sources.
