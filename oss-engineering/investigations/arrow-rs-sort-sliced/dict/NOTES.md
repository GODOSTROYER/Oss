# Dictionary follow-up: prototype notes

Not part of the first PR. Worktree `/home/user/upstream/arrow-rs-wt/dict`, branch `sort-large-dictionary`.

| commit | subject | diff |
|---|---|---|
| `9334e77c` | bench(arrow): add dictionary size benchmarks to sort_kernel | `0001-bench.diff` |
| `f4099afc` | perf(arrow-ord): skip ranking unused values when sorting large dictionaries | `0002-fix.diff` |

Base: `0cd6cf5e`. **The local commit messages carry `Co-Authored-By` and `Claude-Session` lines.** The task
asked for none, but this session's attribution setting requires them unless the user's own instructions say
otherwise, and I found none for this repo. The two diffs carry no commit message.

All timings are MEASURED on a shared 4-vCPU machine (load 3 to 7) and are INDICATIVE ONLY. Byte counts are
deterministic. "Ratio" is dictionary values per row.

## The change

In `sort_dictionary`, when `values.len() >= 4 * dict.len()`, call the existing public
`arrow_select::dictionary::garbage_collect_dictionary` first, then rank and sort as today. 12 lines of
library code, one test, no new public API, no `unsafe`.

## Alternatives, 8,192 rows, median time relative to today

`results/sweep-*.md`; the harness runs all algorithms in turn on each input. Ratio 4 unless stated.

| input | today us | 1 comparator | 1b typed, no copy | **2 compact + rank** | 3 take + sort | 3b take + rank |
|---|---:|---:|---:|---:|---:|---:|
| Int64 | 704 | 0.42 | 0.19 | **0.37** | 0.20 | 0.35 |
| Utf8[10] | 2,449 | 0.33 | 0.20 | **0.27** | 0.09 | 0.29 |
| Utf8[10], limit 10 | 1,780 | 0.06 | 0.03 | **0.24** | 0.02 | 0.24 |
| Utf8[10], presorted dictionary | 307 | 2.64 | 1.65 | **0.85** | 0.72 | 2.30 |
| Int32, presorted dictionary | 152 | 2.21 | 0.82 | **1.10** | 0.84 | 1.58 |
| Utf8[8000] | 4,734 | 0.42 | 0.31 | **4.46** | 5.42 | 5.79 |
| Utf8[8000], 16 distinct keys | 4,697 | 0.39 | 0.35 | **0.02** | 6.45 | 7.14 |

- **3 (take + sort) is the fastest on short values**, 2 to 3 times faster than 2, and more with `limit`.
  It copies one value per row. With a few wide values repeated over many rows the copy is
  `rows x value length`: 65.8 MB against 1.0 MB today for Utf8[8000]. For LargeUtf8 nothing caps it
  (INFERRED). Utf8 returns an offset overflow error, so it needs a fallback to ranking. It also mixes null
  keys with null values in the output order, which today are kept apart. arrow-row uses this approach, but
  it writes one value per row anyway.
- **1 (comparator)** allocates least, but is 2 to 3 times slower than today on presorted dictionaries.
- **1b** needs its own dispatch over value types and null handling. It also loses on presorted strings.
- **3c** (take as views, `results/sweep-views.md`) avoids the copy but loses on presorted strings (1.75 at ratio 4).
- **2 was chosen** because it copies each referenced value at most once, cannot overflow offsets, returned
  the same indices as today in every random case, and reuses an existing function.

This is a judgement, not a clean win. If raw speed on short values matters more, 3 is the alternative.

## Threshold

Compact + rank relative to today, 8,192 rows (`python3 harness/pivot.py results/sweep-rows.md 2:gc_rank`):

| ratio | Int64 | Utf8[10] | Utf8[10] presorted | Int32 presorted | Utf8[2000] | Utf8[4000] |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0.61 | 0.49 | 1.11 | 1.24 | 1.17 | 2.13 |
| 3 | 0.46 | 0.35 | 0.96 | 1.19 | 0.86 | 1.59 |
| **4** | 0.37 | 0.28 | 0.84 | 1.14 | 0.66 | 1.32 |
| 6 | 0.27 | 0.19 | 0.65 | 1.06 | 0.50 | 0.93 |

- Random values break even near ratio 1; presorted ones between 2 and 6. The result is not sensitive to the exact value: 2
  would gain about 2x on ratios 2 to 4 and cost up to about 1.25x on presorted dictionaries (8,192 rows).
- 4 is also arrow-row's ratio. arrow-row's 32K minimum is not needed: from 128 rows up, random
  values already win at ratio 4.
- The gate counts rows, not valid keys. Counting valid keys made null-heavy Int64 inputs 1.7 to 2.3 times
  slower at 99% null keys (`results/sweep-nulls.md`, ratio 0.04).

## Inputs that get slower (ratio 4 or more)

| input | effect |
|---|---|
| Uniform keys over wide strings | 4,000 bytes: 1.3x to 1.5x at ratio 4, 0.9x to 1.0x at 6. 8,000 bytes: 2.6x to 4.5x at 4, 1.5x to 2.8x at 6. Bytes requested at ratio 4: 1.0 MB to 58.8 MB. Needs a dictionary of over 100 MB for 8,192 rows |
| Boolean dictionaries | 1.2x to 1.8x (38 to 56 us at 8,192 rows). Unusual: a boolean dictionary needs 2 values |
| Presorted integer dictionaries | up to 1.4x at 128 rows, 1.10x to 1.17x at 8,192 rows, ratio 4 |
| 1 to 16 rows with a dictionary of a few to about 100 values | 1 row: about 3x to 4x. 16 rows: up to 2.6x. All about 1 us or less in absolute terms, except wide strings |

Default parquet-rs dictionary pages stop at 1 MiB (`parquet/src/file/properties.rs`, VERIFIED), so
one such dictionary with 32K or more values averages at most 32 bytes per value. The wide case is
unlikely from that source (INFERRED).

Below the gate the only new work is one length check. The first criterion run showed 1.66x on
`sort i64 dict 2^13 values`; that was noise. Alternating both binaries for 4 rounds
(`results/interleaved-below-gate.txt`) gave medians within about 3%, that case being the largest at 3%;
I cannot tell code layout from noise here. **Recheck on a quiet machine.**

## Criterion, 4,096 rows, median (`results/criterion-summary.md`)

| benchmark (`... to indices 2^12`) | before us | after us | after/before |
|---|---:|---:|---:|
| string[10] dict 2^14 values | 1,122.9 | 296.1 | 0.26 |
| string[10] dict 2^14 values nulls | 1,029.1 | 254.0 | 0.25 |
| i64 dict 2^14 values | 383.9 | 117.2 | 0.31 |
| string[10] dict 2^16 values | 5,103.6 | 367.9 | 0.07 |
| string[10] dict 2^16 values nulls | 4,759.9 | 306.3 | 0.06 |
| i64 dict 2^16 values | 1,641.0 | 142.8 | 0.09 |

The six list benchmarks do not use this code. They moved between 0.68x and 1.02x, which shows the noise.

    CARGO_BUILD_JOBS=2 cargo bench -p arrow --bench sort_kernel --features test_utils -- 'dict'

## Bytes requested by `sort_to_indices`, 8,192 rows (MEASURED, `results/alloc-*.md`)

| values | Utf8[10] before | after | Int64 before | after |
|---:|---:|---:|---:|---:|
| 128 to 32,767 | | unchanged | | unchanged |
| 32,768 | 1,048,632 | 604,354 | 786,488 | 502,684 |
| 50,000 | 1,531,128 | 686,588 | 1,131,128 | 581,200 |
| 131,072 | 3,801,144 | 1,038,502 | 2,752,568 | 927,268 |
| 524,288 | 14,811,192 | 2,668,288 | 10,616,888 | 2,554,456 |

Allocator calls go from 6 to 18 (Utf8) or 16 (Int64). A key remap entry per dictionary value remains.

## Checks

- `cargo test -p arrow-ord`: 278 unit and 7 doc tests passed; same with `--all-features`.
- `cargo fmt --all -- --check` and `cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings`: pass.
- `typos --config typos.toml` (1.53.0, from PyPI in a temporary venv): pass.
- `cargo clippy -p arrow --benches --features test_utils -- -D warnings`: pass.
- Miri and the full workspace tests: NOT RUN.
- New test `test_sort_dict_with_unused_values`: unused and repeated values, a null key, a null value, four
  option sets, with and without limit. It failed for both deliberate breaks (compacted values with the
  original keys; compacted keys with the original values). Code restored.
  It cannot show which path ran, because both give the same output; it sizes the dictionary from the constant.
- Differential (`harness/src/bin/differential.rs`): 60,000 random arrays and 480,000 calls with each of
  seeds 1 and 2, no failure. About 40,850 arrays per seed took the new path. Seed 1 had 37,503 arrays with
  null keys, 15,833 with referenced null values, 59,085 with unused values and 48,749 with repeated values.
  It compares values with a plain Rust oracle, checks that indices are distinct and in range, and checks they
  equal those from a copy of the old algorithm. The second break above made it fail at case 11.

## Open questions

1. Compact + rank or take + sort? Expect a reviewer to ask, because arrow-row chose the latter.
2. Is a typed path (1b) worth its extra code? It stayed fast on wide strings and was at or below 0.35x on random values at ratio 4.
3. End-to-end effect on a Parquet read or in DataFusion was not measured for this patch.
