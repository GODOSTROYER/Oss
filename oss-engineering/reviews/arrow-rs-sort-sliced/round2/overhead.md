# Overhead review: arrays that are not sliced

Private. Reviewed: version 4, commit `e4a107be`, against the benchmark commit `7271767d`.
All figures are instruction counts (valgrind cachegrind). No wall-clock time was measured, and a
lower instruction count is not proof of a shorter run time.

## Verdict

Approve after changes. One small improvement is worth making (F1). Every figure supplied to this
review reproduces.

## Finding

### F1 (P2): the per-row closures reload the rank vector and `first` from memory for every row

Location: `arrow-ord/src/sort.rs`, `sort_list` (`let rank = ...` and `.map(|index| ...`) and
`sort_list_view` (`let rank = ...`).

Explanation. The closure captures `rank` as a reference to a `Vec` and `first` as a reference to a
`usize`. The generated loop therefore loads the vector's length, the vector's pointer and `first`
from memory for each row. If the closure holds a slice and a copy of `first`, these stay in registers
(or, for list views, partly on the stack) and the extra loads and one shift disappear.

Correction (compiled, formatted and tested in this form):

```diff
 sort_list
-    let rank = child_rank(&array.values().slice(first, last - first), options)?;
+    let rank = &child_rank(&array.values().slice(first, last - first), options)?[..];
     let offsets = array.value_offsets();
     let mut valids = value_indices
         .into_iter()
-        .map(|index| {
+        .map(move |index| {
 sort_list_view
-    let rank = child_rank(&values, options)?;
+    let rank = &child_rank(&values, options)?[..];
```

Effect, extra instructions per row over the baseline at 4,096 rows:

| Input | version 4 | with F1 |
|---|---:|---:|
| List, i64 and bool shapes without null elements | 2.80 to 3.17 | 0.04 to 0.17 |
| List, i64 with null elements | 3.65 | 0.68 |
| ListView, five shapes | 7.12 to 9.10 | 5.34 to 7.10 |

For lists nearly all of the per-row overhead goes away. For the worst list input (one element per
row, sorted child) the total goes from 4.1% above the baseline to 0.2% above it.

Which part does what: the slice saves 2 instructions per list row and 2 per non-empty list view
row; `move` saves 1 more for lists and nothing for list views, so it is only needed in `sort_list`.

How much this matters. No lines are added, so by the scale set for this review it is P2. In
absolute terms it is 3 instructions per row, and 0.26% of the total for random i64 lists. A
maintainer is unlikely to block on it. Three caveats:

- The baseline also reloads the rank vector, so 2 of the 3 instructions are an old cost
  removed, which offsets the cost of rebasing. They are not a cost that version 4 introduced.
- The fixed cost per call does not change (one row: 391 extra for lists, 416 for list views).
- The form is slightly unusual, and a later cleanup could undo it without anyone noticing.

If the owner prefers the plainer code, keeping version 4 and naming the overhead is defensible.

## 1. Reproduction

Instructions per call at 4,096 rows, from the existing build in `fh-v4b`, with the exact command
lines of `measure.sh` (50 calls, no rows argument):

| Case | Baseline | Supplied | Version 4 | Supplied | Extra | Extra per row |
|---|---:|---:|---:|---:|---:|---:|
| list-i64 | 4,740,740 | 4,740,742 | 4,753,171 | 4,753,173 | 12,431 | 3.03 |
| list-i64-nullrows | 4,613,189 | not given | 4,624,649 | not given | 11,460 | 2.80 |
| list-i64-nullelems | 4,833,007 | not given | 4,847,963 | not given | 14,956 | 3.65 |
| list-sorted1 | 320,756 | 320,757 | 333,756 | 333,758 | 13,000 | 3.17 |
| list-bool1 | 593,819 | 593,820 | 606,425 | 606,426 | 12,606 | 3.08 |
| view-i64 | 4,768,717 | 4,768,719 | 4,797,879 | 4,797,881 | 29,162 | 7.12 |
| view-i64-nullrows | 4,639,025 | not given | 4,669,538 | not given | 30,513 | 7.45 |
| view-i64-nullelems | 4,730,687 | not given | 4,762,378 | not given | 31,691 | 7.74 |
| view-sorted1 | 349,744 | 349,746 | 387,020 | 387,022 | 37,276 | 9.10 |
| view-bool1 | 622,484 | 622,484 | 659,686 | 659,687 | 37,202 | 9.08 |

Small arrays (1,000 calls):

| Case | Rows | Baseline | Version 4 | Extra |
|---|---:|---:|---:|---:|
| list-i64 | 1 | 1,974 | 2,366 | 392 |
| list-i64 | 8 | 5,602 | 6,016 | 414 |
| list-i64 | 64 | 48,659 | 49,240 | 581 |
| view-i64 | 1 | 1,984 | 2,396 | 412 |
| view-i64 | 8 | 5,661 | 6,124 | 463 |
| view-i64 | 64 | 49,127 | 49,966 | 839 |

All 16 supplied figures (six pairs at 4,096 rows, two pairs at one row) reproduce to within 2
instructions. No figure was supplied for the other cases.

Resolution. The counts repeat to within 1 or 2 instructions for the same command line, but they are
not exact between command lines. `count list-sorted1 50` gives 320,756 for the baseline and
`count list-sorted1 50 4096`, which asks for the same work, gives 321,083. I repeated both and did not
look for the cause. The tables in section 2 pass the rows argument, so differences below about
330 instructions per call (0.08 per row at 4,096 rows) should not be read as real there. The F1
table uses the `measure.sh` command lines.

## 2 and 3. Alternatives

Instructions per call, with the rows argument given (see "Resolution" above). Version 4 is my own build
of it, made with `build.sh` like the others.

| Case | Rows | Baseline | Version 4 | a | b | c1 | c2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| list-i64 | 4096 | 4740741 | 4753172 | 4740741 | 4753074 | 4753172 | 4740885 |
| list-i64-nullrows | 4096 | 4613344 | 4624648 | 4613189 | 4624304 | 4624649 | 4613580 |
| list-i64-nullelems | 4096 | 4833007 | 4848064 | 4833108 | 4845441 | 4848064 | 4835777 |
| list-sorted1 | 4096 | 321083 | 333756 | 320756 | 333089 | 333756 | 321469 |
| list-bool1 | 4096 | 593819 | 606426 | 593819 | 606159 | 606425 | 594138 |
| list-i64 | 1 | 1974 | 2366 | 1974 | 2022 | 2367 | 2365 |
| list-i64 | 8 | 5602 | 6016 | 5602 | 5671 | 6016 | 5993 |
| list-i64 | 64 | 48659 | 49240 | 48659 | 48896 | 49240 | 49049 |
| view-i64 | 4096 | 4768717 | 4797880 | 4748252 | 4797537 | 4791655 | 4790572 |
| view-i64-nullrows | 4096 | 4639023 | 4669538 | 4620588 | 4669195 | 4663585 | 4662952 |
| view-i64-nullelems | 4096 | 4730687 | 4762293 | 4710135 | 4759420 | 4756068 | 4754985 |
| view-sorted1 | 4096 | 349745 | 387021 | 329278 | 386675 | 372683 | 378834 |
| view-bool1 | 4096 | 622484 | 659686 | 602016 | 659420 | 645349 | 651500 |
| view-i64 | 1 | 1984 | 2396 | 1992 | 2053 | 2393 | 2400 |
| view-i64 | 8 | 5661 | 6124 | 5634 | 5781 | 6113 | 6116 |
| view-i64 | 64 | 49126 | 49966 | 48820 | 49623 | 49887 | 49860 |

### a. Baseline with only the accessor change in `sort_list_view`

```diff
@@ -589,8 +589,8 @@ fn sort_list_view<O: OffsetSizeTrait>(
     limit: Option<usize>,
 ) -> Result<UInt32Array, ArrowError> {
     let rank = child_rank(array.values().as_ref(), options)?;
-    let offsets = array.offsets();
-    let sizes = array.sizes();
+    let offsets = array.value_offsets();
+    let sizes = array.value_sizes();
     let mut valids = value_indices
         .into_iter()
         .map(|index| {
```

Saves 5.0 instructions per valid row against the baseline. So the accessor change hides part of
the cost of the new work in the list view path. For one-element rows, version 4 is 9.1 per row
above the baseline but 14.1 above this variant:

- 11 for the range pass (22 instructions for each two rows in the unrolled loop);
- 3 for the closure: the test for an empty row and the subtraction.

This is a measurement aid, not something to ask for. If the pull request explains the list view
overhead, it should say that the 7 to 9 per row is net of this accessor gain.

### b. Version 4 without slicing when the range covers the whole child

```diff
@@ -570,7 +570,11 @@ fn sort_list<O: OffsetSizeTrait>(
 ) -> Result<UInt32Array, ArrowError> {
     let first = array.offsets().first().as_usize();
     let last = array.offsets().last().as_usize();
-    let rank = child_rank(&array.values().slice(first, last - first), options)?;
+    let mut values = array.values().clone();
+    if last - first != values.len() {
+        values = values.slice(first, last - first);
+    }
+    let rank = child_rank(&values, options)?;
     let offsets = array.value_offsets();
     let mut valids = value_indices
         .into_iter()
@@ -604,7 +608,10 @@ fn sort_list_view<O: OffsetSizeTrait>(
     }
     // 0..0 if all rows are empty
     let min_offset = min_offset.min(max_end);
-    let values = array.values().slice(min_offset, max_end - min_offset);
+    let mut values = array.values().clone();
+    if max_end - min_offset != values.len() {
+        values = values.slice(min_offset, max_end - min_offset);
+    }
     let rank = child_rank(&values, options)?;
     let mut valids = value_indices
         .into_iter()
```

The fixed cost per call falls from 392 to 48 instructions for lists and from 412 to 69 for list
views. The per-row cost does not change: at 4,096 rows it saves about 100 to 670 instructions per
call, and 2,600 to 2,900 when the child has nulls, probably because slicing then recounts them.

Cost: 7 more lines and two more branches, and the not-sliced path no longer runs the same code as the sliced one.
`list_view_visible_values` in arrow-cast has a shortcut of this kind, so it would not look out of
place. I would not ask for it: about 340 instructions per call only show on arrays of a few rows
(about 14% of a one-row call, 0.7% at 64 rows).

### c1. List view: include empty rows in the range and drop both special cases

```diff
@@ -592,29 +592,19 @@ fn sort_list_view<O: OffsetSizeTrait>(
 ) -> Result<UInt32Array, ArrowError> {
     let offsets = array.value_offsets();
     let sizes = array.value_sizes();
-    // Empty rows are left out because their offsets can point anywhere in the child
     let mut min_offset = usize::MAX;
     let mut max_end = 0;
     for (offset, size) in offsets.iter().zip(sizes.iter()) {
-        let (offset, size) = (offset.as_usize(), size.as_usize());
-        if size != 0 {
-            min_offset = min_offset.min(offset);
-            max_end = max_end.max(offset + size);
-        }
+        min_offset = min_offset.min(offset.as_usize());
+        max_end = max_end.max(offset.as_usize() + size.as_usize());
     }
-    // 0..0 if all rows are empty
-    let min_offset = min_offset.min(max_end);
     let values = array.values().slice(min_offset, max_end - min_offset);
     let rank = child_rank(&values, options)?;
     let mut valids = value_indices
         .into_iter()
         .map(|index| {
-            let size = sizes[index as usize].as_usize();
-            if size == 0 {
-                return (index, &[][..]);
-            }
             let start = offsets[index as usize].as_usize() - min_offset;
-            let end = start + size;
+            let end = start + sizes[index as usize].as_usize();
             (index, &rank[start..end])
         })
         .collect::<Vec<(u32, &[u32])>>();
```

Saves 3.5 instructions per row when no row is empty and 1.5 on random lengths 0 to 8, and removes
10 lines net. It passes the sort tests. I would not ask for it: an empty row can have offset 0, and
one such row in a slice stretches the range back to the start of the parent's child, which brings
back the slowness this change removes. The existing comment in the code already answers a maintainer who
suggests this.

### c2. Closures over a plain slice, with `move`

This is F1; the diff is above. I also measured `let rank = rank.as_slice();` on its own line. It
gives the same counts to within 5 instructions per call.

## 4. The accessor statement

Statement: indexing through `OffsetBuffer` / `ScalarBuffer` costs about 3 (list) and 6 (list view)
more instructions per row than indexing the plain slices.

Holds. I built version 4 with only the accessors changed back (`array.offsets()` in `sort_list`,
`array.offsets()` and `array.sizes()` in `sort_list_view`):

| Case (4,096 rows) | Version 4 | Through the wrappers | Extra per row |
|---|---:|---:|---:|
| list-i64 | 4753172 | 4765451 | 3.00 |
| list-i64-nullrows | 4624648 | 4635709 | 2.70 |
| list-i64-nullelems | 4848064 | 4860343 | 3.00 |
| list-sorted1 | 333756 | 346035 | 3.00 |
| list-bool1 | 606426 | 618705 | 3.00 |
| view-i64 | 4797880 | 4821130 | 5.68 |
| view-i64-nullrows | 4669538 | 4690487 | 5.11 |
| view-i64-nullelems | 4762293 | 4785543 | 5.68 |
| view-sorted1 | 387021 | 411588 | 6.00 |
| view-bool1 | 659686 | 684253 | 6.00 |

Precisely: 3 per valid list row, 6 per valid non-empty list view row, and 3 per valid empty list
view row (it reads only the size). Random lengths 0 to 8 have about one empty row in nine, which
gives the 5.68.

Applied to the baseline instead, the list view accessor change is worth 5, not 6 (variant a): that
version of the loop runs short of registers and reloads one saved value per row.

Why. Both wrappers hold a byte buffer. Each index expression goes through `Deref`, which rebuilds
the slice from the pointer and the length in bytes. The closure holds only a reference to the
wrapper, so for every row the loop loads the length, shifts it right by 2 to get elements, and
loads the pointer. From the generated code for list views through the wrappers:

```
mov  0x10(%r10),%rsi     length in bytes
shr  $0x2,%rsi           elements
cmp  %rdi,%rsi           bounds check (also present with plain slices)
jbe  ...
mov  0x8(%r10),%rax      pointer
movslq (%rax,%rdi,4),%r14
```

With plain slices the loop starts at `cmp`, because pointer and element count are already in
registers or on the stack. A list row does this once: one check covers both offsets. A list view
row does it twice, once for each buffer.

Instructions on the path of one non-empty row through the closure loop, counted in the machine code:

| Build | List | ListView |
|---|---:|---:|
| Baseline | 23 | 30 |
| a | 23 | 25 |
| Version 4 | 26 | 28 |
| Version 4 through the wrappers | 29 | 34 |
| c1 | 26 | 26 |
| c2 (F1) | 23 | 26 |

These match the valgrind differences. For list views add 11 per row for the range pass in version 4.

## Commands

Scratch directory `S` = `/tmp/claude-0/s/710034618274/scratchpad/r2-overhead`; worktrees
`/home/user/upstream/arrow-rs-wt/r2-overhead-{a,b,c1,c2,w,v4}`.

| Command | Outcome |
|---|---|
| `S/counts.sh <label> <count binary>`: `measure.sh`'s two instruction loops for one binary | 16 cases for each of 10 count binaries |
| `count <case> 0` and `count <case> 50` under valgrind, as in `measure.sh`, for baseline, version 4 and F1 | section 1 and the F1 table |
| `git worktree add --detach` for the six worktrees; edits applied by `S/edit.py` | done; `bench2` and `final2` still clean afterwards |
| `build.sh r2-overhead-a r2-overhead-b S/build-a-b` | first attempt killed by a machine restart; partial directory deleted, then built |
| `build.sh r2-overhead-c1 r2-overhead-c2 S/build-c1-c2` | built |
| `build.sh r2-overhead-w r2-overhead-v4 S/build-w-v4` | built |
| `cargo build --release --bin count` again in `S/build-w-v4/cand`, for `as_slice` without `move` and then for the F1 diff | built; an incremental rebuild, not a fresh `build.sh` run |
| `nm -C -S` and `objdump -d` on the count binaries, `S/loop.py` | generated code and path lengths above |
| `cargo test -p arrow-ord --lib sort` on b, c1, c2 | 44 passed, 0 failed, each |
| `cargo fmt -p arrow-ord -- --check` on b, c1, c2 and F1 | pass |
| `cargo test -p arrow-ord --lib` on F1 | 278 passed, 0 failed |
| `cargo clippy -p arrow-ord --all-targets --all-features -- -D warnings` on F1 | pass |

`base.commit` and `cand.commit` in my build directories name the commit under each worktree; they
do not show my uncommitted edits.

After the review `r2-overhead-v4` holds the F1 diff, not plain version 4. The plain version 4
binary is kept as `S/count-v4own`.

## Not run

- Any wall-clock measurement or the criterion benchmarks.
- Large offsets (`LargeList`, `LargeListView`), sliced inputs, `limit`, and descending order.
- Other compiler settings (link-time optimisation, one codegen unit, `target-cpu=native`) and
  other architectures. The counts belong to x86-64, Rust 1.100.1 and the default release profile.
- Miri, fuzzers and the wider test suite on the alternatives. Correctness was not this role.
