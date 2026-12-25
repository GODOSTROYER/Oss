# Check of the dictionary review (D1, D2, D3)

Subject: branch `sort-large-dictionary` (`f4099afc`), reviewed in `dict.md`. This is a possible second
pull request, not `sort-sliced-list`.

| finding | verdict | severity |
|---|---|---|
| D1 mask instead of compact | confirmed; "no benefit" is too strong | P2 |
| D2 gate of 4 | partly: the compaction numbers hold, the case for a gate of 2 does not | P3 (was P2) |
| D3 benchmarks | partly: the presorted case is missing, but half the cases do not win | P3 (was P2) |

The main correction: `dict.md` judged masking on presorted integers by instruction count. In time, masking
is worse than those counts suggest, and it still loses at a gate of 2.

## Method

I wrote my own harness and did not run the reviewer's. In my worktree, a switch in the real `sort_dictionary` chose
between ranking everything (today), compacting and masking, at every ratio. All calls went through `sort_to_indices`.
Keys are Int32. "Ir" is callgrind instructions inside that call. Times are medians of 61 interleaved runs on a shared machine (load 5 to 7):
INDICATIVE only. Unless marked otherwise, everything below is VERIFIED.

## D1: confirmed, P2

8,192 rows, 32,768 random strings, uniform keys. Each cell is today / compact / mask.

| value size | bytes requested | last-level misses (simulated, 32 MiB cache) | time in us, INDICATIVE |
|---|---|---|---|
| 10 | 1.05 / 0.63 / 0.67 MB | 13k / 4.8k / 2.5k | 2,451 / 683 / 615 |
| 1,000 | not measured | not measured | 3,477 / 2,026 / 720 |
| 4,000 | 1.05 / 29.6 / 0.67 MB | 43k / 930k / 14k | 3,440 / 6,554 / 731 |
| 8,000 | 1.05 / 58.7 / 0.67 MB | 48k / 1,839k / 16k | 4,633 / 22,654 / 960 |

- The cache result depends on the simulated size. With this host's own 260 MiB cache the effect disappears (4,000
  bytes: 11.7k / 4.6k / 2.5k). With 8 or 32 MiB it matches the reviewer's figures.
- Masking is correct. By reading: no valid key points at an unused value, and `rank` keeps the order of
  the remaining values. By test: 300,000 random arrays (4 key types, 6 value types, null keys and values, sliced
  keys and values) and 2,400,000 option and limit combinations. Masking and compaction gave today's exact
  indices, and the masked order matched a plain Rust oracle. Debug assertions were on.
- The reviewer's diff applies cleanly: 278 unit tests pass, and clippy (all targets and features) and fmt pass on
  `arrow-ord`. It changes 11 lines for 12, with no `unsafe` and no new public item.
- The dictionary notes do not list masking. The author did measure it for list views (`impl-b/NOTES.md`),
  including a loss of up to 2x on Boolean values, so it is not new to them.

**Too strong:** compaction does have benefits. It is cheaper on Boolean values at ratio 4 (1.19x today's Ir against
1.73x) and on 1M values with 100 rows (0.99M Ir against 1.40M; today 269M). It requests slightly less memory for short strings.
None of these outweighs D1.

P2 is right. The slow inputs are rare (a dictionary over 100 MB), but the fix is no larger than the code it replaces.

## D2: partly, P3

**Holds.** Ir relative to today:

| input | compact | mask | `dict.md` said |
|---|---:|---:|---|
| Int32 presorted, 8,192 rows, ratio 4 | 1.04 | 0.87 | 1.05 / 0.87 |
| Int32 presorted, 8,192 rows, ratio 2 | 1.25 | 1.02 | 1.21 / 0.99 |
| Int32 presorted, 8,192 rows, ratio 1 | 1.29 | 1.08 | 1.30 / 1.08 |
| Int32 presorted, 128 rows, ratio 4 | 1.20 | 0.95 | 1.20 / 0.96 |
| Boolean, ratio 4 | 1.19 | 1.73 | 1.20 / 1.76 |
| Int32, 4 values, 1 row | 3.43 | 2.81 | 3.61 / 2.86 |
| string[10], ratio 3 | 0.36 | 0.31 | same |
| string[10], ratio 2 | 0.51 | 0.43 | same |
| string[10], ratio 2, 99% null keys | 0.03 | 0.02 | same |
| string[10], ratio 0.25, 16 distinct keys, 65,536 rows | 0.35 | 0.29 | 0.36 / 0.29 |

**Does not hold: that masking has no loss at a gate of 2 apart from Boolean.**

Time of masking relative to today, presorted Int32 (INDICATIVE):

| rows | ratio 1 | ratio 2 | ratio 3 | ratio 4 | ratio 6 |
|---:|---:|---:|---:|---:|---:|
| 128 | 1.57 | 1.44 | 1.35 | 1.28 | 1.10 |
| 1,024 | 1.20 | 1.14 | 1.09 | 1.01 | 0.89 |
| 8,192 | 1.10 | 1.07 | 1.02 | 0.99 | 0.90 |
| 65,536 | 1.14 | 1.06 | 0.90 | 0.81 | 0.77 |

- Ir also shows a loss at ratio 2: 1.24 at 128 rows, 1.63 for Boolean at 8,192 rows, and 1.19 for presorted
  Int32 when the rows use the first half of the values in order.
- Ir understates the cost partly because masking adds branch mispredictions: at 128 rows and ratio 4,
  343 today and 542 masked (simulated).
- For presorted Int32, 4 is close to break-even for masking. For random values and presorted strings, 2 already wins from 1,024 rows
  up. So the choice between 2 and 4 is a real trade-off, and 2 is not clearly better.

**Why P3.** The gate only affects speed. The author's notes already report these losses and the missed gains, and choose
4 on purpose. The absolute losses are small: under 1 us at 128 rows; at 8,192 rows, under 30 us for Int32 and up to 45 us for Boolean (INDICATIVE).

**Correction:** if D1 is taken, measure the gate again in time, not only in instructions, and include presorted integers at 128 and
1,024 rows. Keep 4 unless that shows otherwise. Agreed: state that a row-count gate misses inputs with many
rows and few distinct keys, and add no second heuristic.

## D3: partly, P3

**Holds:** all twelve dictionary cases use random values and uniform keys. No case is presorted, and none is a known loser. At
the benchmark's own size (4,096 rows, 16,384 values) presorted Int32 costs 1.05x Ir with compaction, and 75 us against 65 us (INDICATIVE).

**Does not hold:**
- "Only inputs that win." The gate needs 16,384 values for 4,096 rows, so the six cases with 2^6 and 2^13 values
  never take the new path. They are controls, and useful ones.
- That AGENTS.md is plainly broken. It describes well-predicted input as "constant lengths, all valid". The
  string[10] and i64 cases without nulls fit those words. Presorted input is a sensible addition, not a literal requirement.
- That the slower inputs are not named. The author's `dict/NOTES.md` has a section on them, including
  Boolean, presorted integers and very small inputs. The pull request text does not exist yet, so it cannot be at fault.

**Correction:** add one presorted integer case at the gate, and copy the list of slower inputs into the
pull request. If the case count must fall, drop 2^16 cases and keep a 2^6 or 2^13 case as a control.

## Not checked

- Time on a quiet machine, aarch64, Miri, the full workspace tests, and the criterion benchmarks themselves.
- The quoted pull request discussions in section 3 of `dict.md`, and D4, which was not assigned to me.
- Correctness on dictionaries over 120 values, beyond comparing the indices of all three versions on the larger cost inputs.

Harness and raw output (temporary): `/tmp/claude-0/s/710034618274/scratchpad/review-verify-dict/`. The switch is in
`review-mode.diff` there. My worktree `/home/user/upstream/arrow-rs-wt/review-verify-dict` is back to a clean checkout.
