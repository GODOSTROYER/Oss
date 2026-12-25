# Round 2, difftest: old code against new code, and test strength

Version reviewed: `e4a107be6dd0` ("version 4"), against `7271767d90dd` (baseline: upstream main plus the
benchmark commit). `git diff` between the two is byte-identical to `0002-fix.diff`
(sha256 `182dec43...`). Everything below was run by me unless it says otherwise.

## Verdict

Approve. I found no input, valid or accepted by the checked constructors, for which version 4 returns
something different from the baseline. One P3 on the test; it does not need to block submission.

## Finding

### DT1 (P3): no test sorts a list view whose child array is empty

- Where: `arrow-ord/src/sort.rs`, `test_sort_sliced_list` (line 5012, the "Only the empty row" block at
  5062); code under test at lines 596 to 606.
- What: the all-empty case is tested only with a 10-element child. The case "every row empty or null and
  the child has length 0" (for example a list view column that is entirely null) is not reached by any
  sort test. The code handles it correctly: the range is `0..0`.
- Evidence: changing `let mut max_end = 0;` to `= 1` leaves all 44 sort tests green, but makes 1,827 of
  100,000 fuzzer arrays panic (`slice(1, 0)` on an empty child).
- How much it matters: little. The mutant is contrived. Any all-empty range that starts at 0 also works on
  an empty child, and the natural wrong versions (clamp removed, clamp with max, clamp moved to `max_end`)
  are all caught. The fuzzer covers the case and it passes.
- Suggested correction: optional. Given the project's preference for few tests, leaving it is reasonable.
  If wanted, one assertion is enough: sort a `ListViewArray` with offsets `[0]`, sizes `[0]` and an empty
  `Int32Array` child.

## 1. Differential test

The round 1 fuzzer was copied twice, `ARROW_ROOT` set to my two worktrees, built with the pinned Rust 1.100.1.
The only source change is an optional fourth argument for the first seed. Both sides are also checked
against the fuzzer's own oracle.

| Run | Arrays | Seeds | Build | Mismatches | Panics | Index dump, base and version 4 |
|---|--:|---|---|--:|--:|---|
| A (round 1 seeds) | 400,000 | 0 onward | overflow checks and debug assertions on | 0 / 0 | 0 / 0 | identical, 94,774,444 bytes, sha256 `23a5acb532ae...` (round 1's value) |
| B (new seeds) | 600,000 | 7,000,000,000 onward | same | 0 / 0 | 0 / 0 | identical, 142,226,352 bytes, `ea52e313fa21...` |
| W (new seeds) | 200,000 | 90,000,000,000 onward | overflow checks and debug assertions off | 0 / 0 | 0 / 0 | identical, 47,248,204 bytes, `87f596a5aecb...` |

"0 / 0" is base / version 4. Coverage counters are the same on both sides. Run B made 4.8 million calls each to
`sort_to_indices`, `lexsort_to_indices` and `sort_limit`, 2.4 million to `sort`, and 1.2 million run-end encoded rounds.
Of its 600,000 arrays, 224,255 had zero length, so 375,745 were really sorted.

Negative control: sorting with the wrong options gives 7,268 mismatches in 20,000 arrays, as in round 1. Broken code is
also detected (see the last table in part 3).

**Extra run.** I wrote a second program for what the round 1 fuzzer leaves out: Float16, Int8, Int16, UInt16, UInt32,
dates, times, timestamp, duration, Decimal32 and 64, year-month and day-time intervals, LargeBinary, inline BinaryView,
long string views with many shared prefixes; children that cannot be ranked (Null, Struct, Dictionary, FixedSizeBinary,
FixedSizeList, List); and short slices of parents with up to about 3,000 rows. 150,000 parents, each sorted as a slice and whole,
4 option sets, with and without a limit: 2.4 million calls. Indices, error texts and panic texts were dumped. The two dumps are
identical (1,278,508,780 bytes, sha256 `ca675b9f4318...`). No panics. Unsupported children return the same error as before.
This program compares two builds only; it has no oracle.

## 2. Invalid input

200,000 seeds (189,475 invalid arrays) with each build, built through unchecked constructors. The output of all four runs is
byte-identical to round 1's saved output, so version 4 behaves like the version round 1 saw, for every case:

| Category (overflow checks on) | base ok, v4 ok | base ok, v4 panics | base panics, v4 ok | both panic |
|---|--:|--:|--:|--:|
| view, bad null row | 18,421 | 31,579 | 0 | 0 |
| view, empty row with out-of-range offset | 15,696 | 0 | 34,304 | 0 |
| view, bad valid row | 21,501 | 0 | 2,057 | 26,442 |
| list, bad offsets | 2,685 | 6,726 | 0 | 30,064 |

With overflow checks off only the first row changes (20,621 and 29,379). No case returned a wrong order in any build.
C1 stands as round 1 described it: a null list view row that breaks the format's bounds rule now panics where it used to sort.
It is a panic, not a wrong result; the format forbids such arrays, and round 1 found that the checked constructors reject them (I did not repeat that check).
The owner has already decided to keep and document this; I have no new reason against that, so I do not raise it again.

## 3. Mutation testing

76 variants of the non-test part, each run with `cargo test -p arrow-ord --lib sort` (44 tests).
All 76 compiled. 60 were caught, 16 survived: 15 benign or equivalent, 1 a minor gap (V05). The unmodified code passes.

Caught only by the new test (24):

- L12 rank whole child, still rebase
- L13 slice(first, last)
- L14 slice(0, last - first)
- L17 slice(0, last) still rebase
- L19 no rebase on either side
- L20 no rebase of start
- L21 no rebase of end
- V10 min_offset from first non-empty row
- V11 max_end = offset + size (last row wins)
- V19 all-empty clamp removed
- V21 clamp applied to max_end instead
- V23 slice(min_offset, max_end)
- V24 slice(0, max_end - min_offset)
- V25 slice(0, max_end) still rebase
- V28 whole child, still rebase
- V29 default options
- V30 early return removed
- V31 early return removed, wrapping_sub
- V32 early return removed, saturating_sub
- V35 early return gives whole rank
- V36 early return only before range
- V37 early return only after range
- V38 no rebase
- V41 end uses raw offset + size

Caught by the new test and by older tests (30):

- L01 first/last swapped
- L02 first = offsets[1]
- L04 first uses last()
- L05 last uses first()
- L06 last = offsets[len-1]
- L09 first +1
- L10 last -1
- L16 slice(first, last - first - 1)
- L18 default options
- L22 rebase by last
- L23 end index without + 1
- L24 start index + 1
- V02 loop guard size > 1
- V03 loop guard inverted
- V06 min and max swapped
- V07 min -> max only
- V08 max -> min only
- V09 min_offset = offset (last row wins)
- V13 max_end ignores size
- V14 max_end + 1
- V15 max_end - 1
- V20 clamp with max
- V27 slice one short
- V33 early return size <= 1
- V34 early return size != 0
- V39 rebase by max_end
- V42 end = start + size - 1
- V43 loop skips first row
- V45 offsets and sizes swapped
- V46 size read from offsets

Caught only by older tests (6); the new test misses these, the suite does not:

- L11 last +1
- V12 max_end from first non-empty row
- V16 min of offset + 1
- V18 min over offset + size
- V44 loop skips last row
- V47 loop zip swapped

### Survivors

Each survivor except E03 was also run through the fuzzer (100,000 arrays) and its index dump compared with the baseline's
(`5f981b021918`). E03 is the baseline itself.

| Survivor | Fuzzer | Judgement |
|---|---|---|
| L03 `first = 0` | same dump | Benign: correct, ranks more than needed |
| L07 `last` = child length | same dump | Benign: correct, wider range |
| L08 `first` one lower | same dump | Benign: correct, one element wider |
| L15 slice to the end of the child | same dump | Benign: correct, wider range |
| L26 `first.min(1)` | same dump | Benign: correct, wider range |
| L25 `saturating_sub(first)` for the start | same dump | Equivalent: list offsets never decrease |
| V01 size guard removed in the loop | same dump | Benign: correct, empty rows widen the range (round 1's T4) |
| V04 `min_offset` starts at 0 | same dump | Benign: correct, wider range |
| V17 `min_offset` one lower | same dump | Benign: correct, one element wider |
| V22 `min_offset = 0` instead of the clamp | same dump | Benign: correct, wider range |
| V26 slice to the end of the child | same dump | Benign: correct, wider range |
| V40 `saturating_sub(min_offset)`, early return kept | same dump | Equivalent: a non-empty row never starts before `min_offset` |
| E01 `offsets()` for `value_offsets()` in the list | same dump | Equivalent results; the difference is speed |
| E02 `offsets()` / `sizes()` in the list view | same dump | Equivalent results; the difference is speed |
| E03 both functions as in the baseline | not run (is the baseline) | Expected: the change keeps behaviour, and the new test passes on the old code |
| **V05 `max_end` starts at 1** | **1,827 panics** | **Real but minor gap: finding DT1** |

The "wider range" survivors show the limit of any result-only test: it cannot see that the fix stopped saving work.
Only the benchmarks can. That is normal for a performance change.

Controls through the same fuzzer: L12 gives 7,501 mismatches, V19 10,546 panics, V30 14,577 panics.

The variants asked for by name: range off by one (L08 to L11, L16, V14 to V17, V27), first and last swapped (L01), rebasing removed on one
side (L20, L21) or both (L19, V38), min and max swapped (V06 to V08), size guard removed in the loop (V01) or the
closure (V30), wrong slice length (L13, L16, V23, V27), clamp removed (V19), accessor confusion (V45 to V47, E01, E02).

## 4. Miri

`test_sort_sliced_list` passes on x86_64 and on i686 (32-bit): 1 passed, 0 failed on each, no undefined behaviour reported.
Miri 0.1.0 (33686a5743, 2026-12-24), with the project's `MIRIFLAGS`. Unlike CI: `cargo miri test` instead of nextest, only this
test, and no `ffi` feature.

## Commands

Scratch directory `S` = `/tmp/claude-0/s/710034618274/scratchpad/r2-difftest`; worktrees `r2-difftest-base`, `-v4`, `-mut` under
`/home/user/upstream/arrow-rs-wt/`.

| Command | Outcome |
|---|---|
| `git diff 7271767d9 e4a107be6` compared with `0002-fix.diff` | identical |
| `cargo build --release` and `--profile wrap` in `S/fz-base`, `S/fz-v4` | exit 0, four times |
| `difft run 400000 X.A.bin` | part 1, run A |
| `difft run 600000 X.B.bin 7000000000` | part 1, run B |
| `target/wrap/difft run 200000 X.W.bin 90000000000` | part 1, run W |
| `cmp`, `sha256sum` on the dumps | identical, three times |
| `difft neg 20000` (version 4) | 7,268 mismatches, as expected |
| `cargo build --release --bin extra`, then `extra 150000 x.X.bin 0` | dumps identical |
| `difft unchecked 200000`, two builds, two profiles; `cmp` with round 1's `u.*` files | identical, four times |
| `python3 -I mutate.py mutation.tsv` | 60 caught, 16 survived |
| `python3 -I survivors.py` | the survivor table and the controls |
| `cargo +nightly miri setup` / `miri test --target T -p arrow-ord --lib sliced_list`, T = x86_64 and i686 | exit 0 |

The first try of the version 4 fuzzer build was cut off by a machine restart and was run again from the start; the first version of the
extra program did not compile and was corrected. No result above comes from either.

## Not run

- Benchmarks or any timing. The machine was shared and busy.
- The full `arrow-ord` suite, other crates, clippy, fmt, docs. Mutants were run against tests whose name contains `sort` only.
- Children with more than `u32::MAX` elements.
- Arrays received from another library through FFI. Invalid arrays were built with unchecked constructors instead.
- Miri on the whole crate or on the fuzzer.

`bench2`, `final2` and my three worktrees are at their commits with no local changes.
