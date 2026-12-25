# Review: ranking only the used values when sorting a dictionary (`sort-large-dictionary`)

Reviewed: `f4099afc` on top of `9334e77c`. This is a possible second pull request, not part of `sort-sliced-list`.

## Verdict: needs rework

The prototype returns correct results, and the problem is real. But it copies the used values into a new
dictionary, and it does not need to. Setting the unused values to null with the existing `nullif` kernel and
ranking the original array gives the same indices. It is about the same size, cheaper on nearly every input
I measured, and removes the worst slowdown (wide strings). Propose that version, after the first change merges.

## Findings

### D1 (P2) Compacting copies values for no benefit, and is slower than today on wide values
`arrow-ord/src/sort.rs`, `sort_dictionary`, call to `garbage_collect_dictionary`.

`rank` only needs to know which values to skip, and it already skips nulls. Compacting copies each used value
and rewrites every key. VERIFIED, 32,768 random strings, 8,192 rows (last-level misses are simulated reads + writes):

| value size | bytes requested: today / compact / mask | last-level misses: today / compact / mask | time in us, INDICATIVE |
|---|---|---|---|
| 1,000 | 1.05 / 7.84 / 0.67 MB | not measured | 3,556 / 1,984 / 770 |
| 4,000 | 1.05 / 29.5 / 0.67 MB | 46k / 924k / 14k | 3,571 / 6,784 / 773 |
| 8,000 | 1.05 / 58.5 / 0.67 MB | not measured | 4,291 / 12,167 / 871 |

Such a dictionary is over 100 MB, so this input is rare. The author's notes already report the slowdown. What
they miss is that it is avoidable: masking is not among the alternatives they tried.

**Correction**, tested in my worktree (not committed anywhere):

```diff
diff --git a/arrow-ord/src/sort.rs b/arrow-ord/src/sort.rs
index cf2256649..4651f21c0 100644
--- a/arrow-ord/src/sort.rs
+++ b/arrow-ord/src/sort.rs
@@ -12,7 +12,7 @@ use arrow_buffer::ArrowNativeType;
 use arrow_buffer::BooleanBufferBuilder;
 use arrow_data::{ArrayDataBuilder, ByteView, MAX_INLINE_VIEW_LEN};
 use arrow_schema::{ArrowError, DataType};
-use arrow_select::dictionary::garbage_collect_dictionary;
+use arrow_select::nullif::nullif;
 use arrow_select::take::take;
 use std::cmp::Ordering;
 use std::sync::Arc;
@@ -20,9 +20,9 @@ use std::sync::Arc;
 use crate::rank::{can_rank, rank};
 pub use arrow_schema::SortOptions;
 
-// Compacting a dictionary scans and remaps all of its values, so only do it when the
-// dictionary has enough unused values for skipping their ranking to pay off.
-const DICTIONARY_COMPACT_RATIO: usize = 4;
+// Finding the unused values of a dictionary has a cost, so only do it when there are
+// enough of them for skipping their ranking to pay off.
+const DICTIONARY_UNUSED_RATIO: usize = 4;
 
 /// Sort the `ArrayRef` using `SortOptions`.
 ///
@@ -551,15 +551,14 @@ fn sort_dictionary<K: ArrowDictionaryKeyType>(
     options: SortOptions,
     limit: Option<usize>,
 ) -> Result<UInt32Array, ArrowError> {
-    let compacted;
-    let dict = if dict.values().len() >= dict.len().saturating_mul(DICTIONARY_COMPACT_RATIO) {
-        compacted = garbage_collect_dictionary(dict)?;
-        &compacted
+    let keys: &PrimitiveArray<K> = dict.keys();
+    let values = dict.values();
+    let rank = if values.len() >= dict.len().saturating_mul(DICTIONARY_UNUSED_RATIO) {
+        let unused = BooleanArray::new(!&dict.occupancy(), None);
+        child_rank(nullif(values.as_ref(), &unused)?.as_ref(), options)?
     } else {
-        dict
+        child_rank(values.as_ref(), options)?
     };
-    let keys: &PrimitiveArray<K> = dict.keys();
-    let rank = child_rank(dict.values().as_ref(), options)?;
 
     // create tuples that are used for sorting
     let mut valids = value_indices
@@ -4960,7 +4959,7 @@ mod tests {
             Some(3),
             Some(12),
         ]);
-        let mut values = vec![Some(-1); keys.len() * DICTIONARY_COMPACT_RATIO];
+        let mut values = vec![Some(-1); keys.len() * DICTIONARY_UNUSED_RATIO];
         values[3] = Some(5);
         values[7] = None;
         values[12] = Some(5);
```

Why it is correct: no valid key points at an unused value, so its rank is never read. Used values keep their
relative order, and used nulls still share the null rank.

Checks on this version (VERIFIED): 200,000 random arrays through the real `sort_dictionary` (seed 404) and
600,000 through a copy that masks at every ratio; `cargo test -p arrow-ord --lib` 278 passed; clippy and
fmt on `arrow-ord` clean. It needs no `unsafe` and no new public item.

Where masking is worse than compacting:
- Boolean values: 1.76x today's instructions, against 1.20x (0.95M instructions today).
- 1M values and 100 rows: 1.40M instructions against 1.00M. Today takes 269M, so both are over 190x better.
- It sometimes requests slightly more memory, for example 668 KB against 602 KB for `s10 32768 8192`.

### D2 (P2) The gate of 4 does not fit compaction well, and should be re-chosen for masking
`DICTIONARY_COMPACT_RATIO` in `arrow-ord/src/sort.rs`.

Instructions relative to today, 8,192 rows unless stated (VERIFIED, callgrind):

| side of the gate | input | compact | mask |
|---|---|---:|---:|
| open, loses | Int32, presorted, ratio 4 | 1.05 | 0.87 |
| open, loses | Int32, presorted, ratio 4, 128 rows | 1.20 | 0.96 |
| open, loses | Boolean, ratio 4 | 1.20 | 1.76 |
| open, loses | Int32, 4 values, 1 row | 3.61 | 2.86 |
| closed, misses a gain | string[10], random, ratio 3 | 0.36 | 0.31 |
| closed, misses a gain | string[10], random, ratio 2 | 0.51 | 0.43 |
| closed, misses a gain | string[10], ratio 2, 99% null keys | 0.03 | 0.02 |
| closed, misses a gain | string[10], ratio 2, 16 distinct keys | 0.06 | 0.05 |
| closed, misses a gain | string[10], ratio 0.25, 16 distinct keys, 65,536 rows | 0.36 | 0.29 |
| closed, correct | Int32, presorted, ratio 2 | 1.21 | 0.99 |
| closed, correct | Int32, presorted, ratio 1 | 1.30 | 1.08 |
| closed, correct | string[10], random, ratio 0.5 | 1.03 | 0.95 |
| closed, correct | string[10], 64 values, 4,096 rows | 1.13 | 1.13 |

4 is a safe choice for compaction on random values, but not a break-even point. With masking, a gate of 2 had no
loss at 8,192 rows in these cases, except Boolean (INFERRED for Boolean at ratio 2, from ratios 4 and 64).
**Correction:** sweep ratios 1, 2, 3 and 4 for the masking version on a quiet machine, then pick. 2 is my
candidate. No row-count gate can catch the case with few distinct keys and many rows. State that limit in the
pull request; do not add a second heuristic for it.

### D3 (P2) The benchmarks show only inputs that win
`arrow/benches/sort_kernel.rs`, commit `9334e77c`.

All twelve cases use random values with uniform keys, at ratios 1/64, 2, 4 and 16. AGENTS.md asks for
well-predicted input as well, and for the inputs that get slower to be named. **Correction:** add a presorted
integer dictionary at the chosen ratio, and one just below it. Name Boolean dictionaries and very small
inputs in the description as slower. To limit the count, drop some of the 2^6 and 2^16 cases.

### D4 (P3) The new test passes with the optimisation switched off
`test_sort_dict_with_unused_values`. VERIFIED: I made the gate unreachable and the test still passed.

The test does check correctness, and it sizes its input from the constant, which is good. But a reviewer of
#12008 asked for tests that prove the new path ran. **Correction:** move the ranking step into a small private
function and assert on its ranks (an unused value gets the null rank), or say in the pull request that the
test covers correctness only.

## 1. Correctness

No defect found.

- Read `garbage_collect_dictionary`, `occupancy`, `filter`, `rank` and `DictionaryArray::try_new`. Keys under
  null slots are ignored by `occupancy` and mapped to 0; new keys are never larger than the old ones, so the
  key type cannot overflow; all-null keys give an empty dictionary, which `try_new` accepts (VERIFIED by reading).
- Unsupported value types (FixedSizeBinary, Struct, Null) return a "not supported in rank" error and do not
  panic (VERIFIED).
- `cargo test -p arrow-ord --lib`: 278 passed (VERIFIED).

Randomized check, my own harness. The oracle is plain Rust data and never reads an Arrow array. It checks length,
distinct indices, value order, and that null keys stay outside null values. It also requires the exact
indices of the old algorithm. Debug assertions and overflow checks were on. Seeds 101, 202 and 303, no failure:

| covered | count |
|---|---:|
| arrays | 600,000 |
| `sort_to_indices` calls (4 option sets, 3 limits) | 7,200,000 |
| arrays that took the new path | 347,802 |
| ... exactly at the gate | 58,095 |
| ... with null keys | 186,032 |
| ... with only null keys | 109,487 |
| ... with a used null value | 124,903 |
| ... with an out-of-range key under a null | 161,481 |
| ... with sliced keys | 171,186 |
| ... with duplicate used values | 74,463 |
| ... with the full 8-bit key space | 21,050 |

All 8 key types have 75,000 arrays each. There are 14 value types: Int8, Int32, Int64, Decimal128, Decimal256, Date32, Float64 (NaN, signed
zero, infinities), Boolean, and the string and binary types including views. Flipping the null order for small
dictionaries made the check fail, so it can detect that kind of error.

## 2. Method for the cost numbers

Instruction counts are from callgrind, collected only inside the sort call. Bytes are from a counting
allocator. Each value is distinct, and keys are Int32. Times are medians of 41 interleaved runs on a shared
machine with load near 7: INDICATIVE only. Instruction counts hide the cost of copying wide values, so for those use
bytes, cache misses and time. Input format: type (`s10` = 10-byte string, `v10` = string view), values, rows,
distinct keys (`uni` = uniform over all), value order, null-key fraction, limit.

| input (type values rows distinct-keys order key-nulls limit) | Ir today | gc/today | mask/today | bytes today | bytes gc | bytes mask |
|---|---:|---:|---:|---:|---:|---:|
| i32 24576 8192 uni rand 0 none | 5872372 | 0.56 | 0.48 | 426040 | 376912 | 369992 |
| i32 16384 8192 uni rand 0 none | 4267758 | 0.72 | 0.63 | 327736 | 334588 | 334152 |
| i32 32768 8192 uni sorted 0 none | 2130668 | 1.05 | 0.87 | 524344 | 415800 | 405832 |
| i32 32768 8192 uni rand 0 none | 7394181 | 0.44 | 0.39 | 524344 | 414716 | 405832 |
| i32 131072 8192 uni sorted 0 none | 4390745 | 0.54 | 0.46 | 1703992 | 831996 | 835912 |
| i64 32768 8192 uni rand 0 none | 8072441 | 0.41 | 0.37 | 786488 | 501156 | 536872 |
| i64 65536 100 uni rand 0 none | 14052058 | 0.01 | 0.01 | 1312376 | 275552 | 292712 |
| s10 8192 8192 uni rand 0 none | 7666499 | 0.82 | 0.71 | 360504 | 415240 | 560440 |
| i64 1048576 100 uni rand 0 none | 269302790 | 0.00 | 0.01 | 20973176 | 4330592 | 4593512 |
| s10 16384 8192 uni rand 0 none | 14764626 | 0.51 | 0.43 | 589880 | 501574 | 596280 |
| s10 32767 8192 uni rand 0 none | 29920306 | 0.28 | 0.24 | 1048604 | 604098 | 667956 |
| s10 32768 8192 uni sorted 0 none | 4850062 | 0.76 | 0.49 | 1048632 | 604984 | 667960 |
| s10 16384 8192 uni sorted 0 none | 3113179 | 1.09 | 0.73 | 589880 | 503086 | 596280 |
| s10 8192 8192 uni sorted 0 none | 2241885 | 1.34 | 0.98 | 360504 | 415240 | 560440 |
| s10 4096 8192 uni sorted 0 none | 1810956 | 1.27 | 1.10 | 245816 | 330136 | 345912 |
| s10 4096 8192 uni rand 0 none | 4322198 | 1.03 | 0.95 | 245816 | 330178 | 345912 |
| s10 32768 8192 uni rand 0 10 | 29090102 | 0.25 | 0.21 | 1048632 | 602086 | 667960 |
| s10 131072 8192 uni rand 0 none | 130087617 | 0.07 | 0.06 | 3801144 | 1038418 | 1098040 |
| s10 32768 8192 uni rand 0.99 none | 28911092 | 0.02 | 0.01 | 984848 | 239220 | 217104 |
| s10 16384 8192 16 rand 0 none | 13948243 | 0.06 | 0.05 | 589880 | 232564 | 203832 |
| s10 16384 65536 16 rand 0 none | 17724311 | 0.36 | 0.29 | 1507384 | 1379444 | 1121336 |
| s10 16384 65536 uni rand 0 none | 26043015 | 1.11 | 1.04 | 1507384 | 2054468 | 1907000 |
| s10 16384 8192 uni rand 0.99 none | 13538632 | 0.03 | 0.02 | 525976 | 170886 | 145304 |
| s1000 32768 8192 uni rand 0 none | 25857903 | 0.33 | 0.25 | 1048632 | 7835140 | 667960 |
| s4000 32768 8192 uni rand 0 none | 25867522 | 0.41 | 0.25 | 1048632 | 29511316 | 667960 |
| v10 32768 8192 uni rand 0 none | 12869754 | 0.34 | 0.30 | 1310776 | 674116 | 799056 |
| v100 32768 8192 uni rand 0 none | 18788777 | 0.29 | 0.27 | 1310776 | 676684 | 799728 |
| bool 32768 8192 uni rand 0 none | 952850 | 1.20 | 1.76 | 262200 | 329108 | 274784 |
| i32 64 16 uni rand 0 none | 9014 | 1.25 | 1.05 | 1080 | 1268 | 1232 |
| s10 64 16 uni rand 0 none | 32078 | 0.50 | 0.39 | 2104 | 1738 | 1728 |
| s10 4 1 uni rand 0 none | 2552 | 3.26 | 2.52 | 184 | 610 | 672 |
| i32 4 1 uni rand 0 none | 2236 | 3.61 | 2.86 | 120 | 560 | 560 |
| i32 512 128 uni sorted 0 none | 30891 | 1.20 | 0.96 | 8248 | 6812 | 6664 |
| s10 512 128 uni rand 0 none | 338308 | 0.39 | 0.33 | 16440 | 9844 | 10744 |
| s10 64 4096 uni rand 0 none | 398185 | 1.13 | 1.13 | 67384 | 67552 | 67872 |
| i32 64 4096 uni rand 0 none | 379543 | 1.14 | 1.14 | 66360 | 66528 | 66800 |
| s8000 32768 8192 uni rand 0 none | 25858560 | 0.51 | 0.24 | 1048632 | 58459188 | 667960 |
| i32 16384 8192 uni sorted 0 none | 1818722 | 1.21 | 0.99 | 327736 | 335148 | 334152 |
| i32 8192 8192 uni sorted 0 none | 1594168 | 1.30 | 1.08 | 229432 | 280792 | 298312 |
| i32 24576 8192 uni sorted 0 none | 2039052 | 1.12 | 0.90 | 426040 | 376644 | 369992 |
| i32 49152 8192 uni sorted 0 none | 2506646 | 0.90 | 0.76 | 720952 | 487432 | 477512 |
| i32 8192 8192 uni rand 0 none | 2754948 | 1.01 | 0.88 | 229432 | 280792 | 298312 |
| s10 24576 8192 uni rand 0 none | 22279701 | 0.36 | 0.31 | 819256 | 557836 | 632120 |
| s10 24576 8192 uni sorted 0 none | 3980353 | 0.90 | 0.59 | 819256 | 557122 | 632120 |
| s10 49152 8192 uni sorted 0 none | 6585189 | 0.58 | 0.37 | 1507384 | 683152 | 739640 |
| bool 8192 128 uni rand 0 none | 157720 | 0.43 | 2.00 | 34872 | 37264 | 38240 |
| i64 1048576 8192 uni rand 0 none | 270667973 | 0.02 | 0.02 | 21102648 | 4717856 | 4981032 |
| s8000 32768 8192 16 rand 0 none | 25039711 | 0.04 | 0.03 | 1048632 | 427988 | 275512 |

## 3. What maintainers are likely to object to

I read #12008, #12043, #11901, #11413 and #12401 through a tool that summarises pages, so comments may be missing.

- **Threshold evidence (#12008).** jayzhan211 asked for ratios on both sides of the threshold with scattered
  keys, found slowdowns just above the proposed cutoff, and had it raised to 256. Expect the same for "4". See D2.
- **What the gate counts (#12008).** The same reviewer objected that the gate counted rows and not the real
  work, with slowdowns on null-heavy and repeated keys. Here, counting rows is the safe direction: it misses
  gains but causes no loss on those inputs.
- **Proof that the path ran (#12008).** See D4.
- **Why not `garbage_collect_dictionary`?** Issue #11901 rejected it for arrow-row because it still allocates a
  remap as long as the dictionary. Masking has no remap, but it still fills one rank per dictionary value.
- **Why different from arrow-row (#12043)?** arrow-row gathers one value per row, with a 32K minimum and the same
  ratio of 4. The answer for sort: masking copies no values and cannot overflow offsets.
- **Slowing the common case.** On #12401 alamb worried about dictionaries where every value is used. Below the
  gate this change adds one length comparison.

I found no open pull request for this change. #12823 (open, `lexsort_to_indices`) may touch the same file. Check
again, and check for an issue and its assignee, before proposing.

## 4. What to do before proposing

1. Replace compaction with masking (D1).
2. Re-sweep the gate on a quiet machine (D2).
3. Add the presorted benchmark and name the slower inputs (D3).
4. Settle the test question (D4).

## Not checked

- Wall-clock time on a quiet machine, aarch64, Miri, the full workspace tests and the criterion benchmarks.
- Correctness on dictionaries over 400 values: the random check stays at or below that.
- Any end-to-end effect in DataFusion or a Parquet read.
- The full text of the pull request discussions (see section 3).

Harness: `/tmp/claude-0/s/710034618274/scratchpad/review-dict/h` (temporary). It needs a review-only function that is
in `/tmp/claude-0/s/710034618274/scratchpad/review-dict/sort.review.rs`, not in the branch.
