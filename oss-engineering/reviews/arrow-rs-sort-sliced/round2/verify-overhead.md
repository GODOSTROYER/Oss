# Verification of the overhead review

Private. Checked: finding F1 of `overhead.md` against version 4 (`e4a107be`), baseline `7271767d`.
I built all binaries myself in new worktrees. x86-64, Rust 1.100.1.

## Verdict

| Finding | Verdict | Severity claimed | Severity after check |
|---|---|---|---|
| F1 | partly | P2 | P3 |

The measurements are right and the proposed diff is correct. But the gain exists only with the default
release profile. With one codegen unit, version 4 and the proposed code run exactly the same number
of instructions. Recommendation: keep version 4 as it is and name the overhead in the pull request.

## What holds

**The counts reproduce.** Instructions per call, 4,096 rows, default release profile. "Extra" is per
row, over the baseline. The last four rows (64-bit offsets) are new.

| Case | Baseline | Version 4 | F1 | Extra, version 4 | Extra, F1 |
|---|---:|---:|---:|---:|---:|
| list-i64 | 4,740,741 | 4,753,172 | 4,740,885 | 3.03 | 0.04 |
| list-i64-nullrows | 4,613,189 | 4,624,648 | 4,613,579 | 2.80 | 0.10 |
| list-i64-nullelems | 4,833,006 | 4,847,963 | 4,835,676 | 3.65 | 0.65 |
| list-sorted1 | 320,756 | 333,756 | 321,469 | 3.17 | 0.17 |
| list-bool1 | 593,819 | 606,425 | 594,138 | 3.08 | 0.08 |
| view-i64 | 4,768,718 | 4,797,880 | 4,790,572 | 7.12 | 5.34 |
| view-i64-nullrows | 4,639,024 | 4,669,538 | 4,662,952 | 7.45 | 5.84 |
| view-i64-nullelems | 4,730,687 | 4,762,378 | 4,755,070 | 7.74 | 5.95 |
| view-sorted1 | 349,745 | 387,020 | 378,834 | 9.10 | 7.10 |
| view-bool1 | 622,483 | 659,686 | 651,500 | 9.08 | 7.08 |
| large list-i64 | 4,740,725 | 4,753,154 | 4,740,867 | 3.03 | 0.03 |
| large list-sorted1 | 321,083 | 333,757 | 321,470 | 3.09 | 0.09 |
| large view-i64 | 4,768,851 | 4,797,532 | 4,790,224 | 7.00 | 5.22 |
| large view-sorted1 | 350,255 | 387,035 | 378,849 | 8.98 | 6.98 |

**The explanation holds for this profile.** In the version 4 list loop, each row loads `first`
(`mov (%r10),%rdx`), the vector length (`mov 0x10(%r11),%rdx`) and the vector pointer
(`add 0x8(%r11),%rdi`). In the F1 loop all three are in registers. The baseline loop also loads the
vector length and pointer for every row, as the finding says.

**The diff is correct.** The temporary vector lives to the end of the function, because it is the
operand of a borrow in a `let`. The code is safe Rust with the same bounds checks. 278 unit tests,
formatting and clippy pass. `move` without the slice does not compile ("captured variable cannot
escape `FnMut` closure body"), so in `sort_list` the two edits depend on each other.

## What does not hold

**The cost is not a property of the source.** The finding presents the reloads as a result of what
the closure captures. They remain only because the default profile splits the crate into several
codegen units and leaves the loop as a separate function. With one codegen unit they are gone
from version 4 as well:

| Profile | Case | Baseline | Version 4 | F1 | Extra per row, both |
|---|---|---:|---:|---:|---:|
| 1 codegen unit | list-i64 | 4,701,734 | 4,710,064 | 4,710,064 | 2.03 |
| 1 codegen unit | list-sorted1 | 312,501 | 321,399 | 321,399 | 2.17 |
| 1 codegen unit | view-i64 | 4,701,037 | 4,759,302 | 4,759,302 | 14.22 |
| 1 codegen unit | view-sorted1 | 312,813 | 378,755 | 378,755 | 16.10 |
| 1 codegen unit, fat LTO | list-i64 | 4,681,083 | 4,689,371 | 4,689,371 | 2.02 |
| 1 codegen unit, fat LTO | list-sorted1 | 308,125 | 316,981 | 316,981 | 2.16 |
| 1 codegen unit, fat LTO | view-i64 | 4,684,486 | 4,738,609 | 4,738,609 | 13.21 |
| 1 codegen unit, fat LTO | view-sorted1 | 312,537 | 374,337 | 374,337 | 15.09 |

The version 4 and F1 binaries differ (different checksums, separate worktrees and target
directories), so the equal counts do not come from measuring one binary twice. In the fat LTO
build, `sort_list` and `sort_list_view` also have the same machine code size in both.

For applications built this way F1 changes nothing. It also does not remove the list overhead there:
2 instructions per row remain.

**No time difference is visible.** A short wall-clock run at 4,096 rows, 12 rounds per case with the
builds alternating, gives (median of the 12 medians, then the fastest sample, in microseconds):

| Case | Baseline | Version 4 | F1 |
|---|---:|---:|---:|
| List, one element, sorted child | 45.6 / 30.8 | 34.3 / 26.6 | 34.4 / 30.5 |
| ListView, one element, sorted child | 34.7 / 30.5 | 38.6 / 30.1 | 38.2 / 29.7 |
| List, random lengths | 611 / 394 | 513 / 387 | 502 / 392 |
| ListView, random lengths | 660 / 392 | 682 / 497 | 591 / 400 |

The machine was noisy: medians of one build varied by up to a factor of about 2.3. This run cannot show that the
effect is zero. It only shows that nothing supports a gain. Do not quote these times.

## Why P3

- 0.26% of the instructions for random lists, about 4% for the most favourable list input, and no
  gain with one codegen unit.
- Two of the three instructions are there in the baseline too, and `sort_dictionary` and
  `sort_fixed_size_list` use the same plain `let rank = child_rank(...)?;`. F1 would make two of
  the four callers look different for a reason a reader cannot see.
- A search found no other `let x = &f(...)?[..];` in the repository. A maintainer may ask why it is there, and by the project's
  rules it would then need a comment or a benchmark that shows a gain. AGENTS.md asks for the
  smallest change that keeps the gain; F1 is not needed for the gain of this pull request.
- "No lines are added" measures the size of the change, not how much the problem matters.

## Recommended action

No code change. In the pull request, say that arrays that are not sliced do a little more work
per row. If a number is given, name the build profile with it: the list view figure of 7 to 9
instructions per row holds only for the default profile. It is 13 to 16 with one codegen unit, up
to 21% of the instructions for one-element rows over a sorted child. I did not look into why.
This affects only how the overhead is described. It is not a new defect.

## Commands

`S` = `/tmp/claude-0/s/710034618274/scratchpad/r2-verify-overhead`; worktrees
`/home/user/upstream/arrow-rs-wt/r2-verify-overhead-{base,v4,f1}`.

| Command | Outcome |
|---|---|
| `git worktree add --detach` three times; F1 applied in `-f1` | diff identical to the reviewer's `r2-overhead-v4` worktree |
| `sh S/build.sh base`, `v4`, `f1`: the project harness plus cases for 64-bit offsets | built |
| `sh S/ir.sh "" <14 cases>`: cachegrind, (50 calls minus 0 calls) / 50 | first table |
| `python3 S/dis.py`: `objdump` of the closure loops, default profile | reloads as described |
| `sh S/lto.sh`: `CARGO_PROFILE_RELEASE_LTO=fat CARGO_PROFILE_RELEASE_CODEGEN_UNITS=1` | built |
| The same build with only `CARGO_PROFILE_RELEASE_CODEGEN_UNITS=1` | built |
| `sh S/ir.sh -lto ...`, `sh S/ir.sh -cgu1 ...`, four cases each | second table |
| `sha256sum S/count-*`, `nm -C -S` on the fat LTO binaries | binaries differ, function sizes equal |
| `python3 S/wall.py` | third table, output in `S/wall.out` |
| `cargo fmt -p arrow-ord -- --check` on F1 | pass |
| `cargo test -p arrow-ord --lib sort` on F1 | 44 passed, 0 failed |
| `cargo test -p arrow-ord --lib` on F1 | 278 passed, 0 failed |
| `cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings` on F1 | pass |
| `cargo check -p arrow-ord` with `move` but without the slice in `sort_list` | does not compile; reverted |
| `git grep` for the `&f(...)?[..]` form | only the two F1 lines |

## Not run

- The criterion benchmarks, or timing on a quiet machine.
- The reviewer's variants a, b, c1 and the wrapper comparison, and the one-row fixed cost: not
  part of F1.
- `target-cpu=native`, thin LTO, other architectures, Miri. F1 adds no `unsafe` code.
