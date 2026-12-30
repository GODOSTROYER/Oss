# Arrow Rust pull request overlap

On 30 December 2026 UTC, the five diffs for four selected contributions applied to
[main at 709214c](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7).
None of the five PRs below had landed. The closest overlap is the dense
union encoder. Coordinate with its author before proposing a second change.

| Rank | Upstream snapshot | What the selected patch does on that head |
|---|---|---|
| [1](../) | [#12823](https://github.com/apache/arrow-rs/pull/12823) · open · `131b5e73` | Both the benchmark and fix apply. |
| [1](../) | [#13012](https://github.com/apache/arrow-rs/pull/13012) · open · `9556875e` | Both apply. |
| [20](../../20-union/) | [#12235](https://github.com/apache/arrow-rs/pull/12235) · open draft · `1f5c3835` | Conflict at `arrow-row/src/lib.rs:904`. The [draft-specific version](on-12235.diff) applies. |
| [21](../../21-dictionary/) | [#12933](https://github.com/apache/arrow-rs/pull/12933) · closed unmerged · `5e5b76bc` | Conflict at `arrow-string/src/like.rs:468` in the scalar ILIKE dispatch. |
| [21](../../21-dictionary/) | [#12950](https://github.com/apache/arrow-rs/pull/12950) · closed unmerged · `304e2e68` | All comparison hunks apply. The full patch conflicts at `like.rs:1725` in older test context. |
| [22](../../22-casts/) | [#13012](https://github.com/apache/arrow-rs/pull/13012) · open · `9556875e` | Conflict at `arrow-cast/src/cast/binary.rs:5`. The [import adjustment](on-13012.diff) applies. |

Each comparison version contains only the increment for its named head.
Use it in place of the selected patch on that head. Keep the selected
patches for 709214c. A successful application establishes textual compatibility.

## What changed upstream

**1 · List and LargeList sorting.** #12823 packs fixed-width lexsort keys.
#13012 changes run-end array construction. Both still rank the entire
child in [#12823](https://github.com/apache/arrow-rs/blob/131b5e73ce97087679175acad39d5dd112f82461/arrow-ord/src/sort.rs#L563-L575)
and [#13012](https://github.com/apache/arrow-rs/blob/9556875e3fcdcbb3ec2295bca813cb944a7764fe/arrow-ord/src/sort.rs#L565-L577).
Merged [#7996](https://github.com/apache/arrow-rs/pull/7996),
[#11359](https://github.com/apache/arrow-rs/pull/11359) and
[#11360](https://github.com/apache/arrow-rs/pull/11360) restricted list
work in row conversion, casts and take capacity estimates respectively.
The [709214c replay](../#cost-and-controls) recorded 50 wins in 50 sliced
pairs, 25 in 50 compact pairs and two in ten one-row pairs.

**20 · Dense union encoding.** [#11771](https://github.com/apache/arrow-rs/pull/11771)
merged as `76d0ac0b`, correcting union ordering. Its follow-up #12235
[encodes the whole child and retains its logical nulls](https://github.com/apache/arrow-rs/blob/1f5c3835df6651eb0972eee99cc6ee6be1db956b/arrow-row/src/lib.rs#L906-L925).
It uses row tags and a fixed-width shortcut. Rank 20 bounds each dense
child's referenced interval before conversion. The comparison patch gets
row bytes and logical nulls from the same sliced child so rebased indices
address both. It keeps the dictionary exception, the 2× cutoff and four
tests. A fifth test compares three two-row windows with the whole encoding
under four sort options. Open [#12186](https://github.com/apache/arrow-rs/pull/12186)
uses similar bounds for IPC writes. The [rank 20 timings](../../20-union/#release-results)
on 39b2dd7 show a 0.086 median ratio for 32 dense slices and 1.034 for
eight full-span slices. Those results predate this comparison patch.

**21 · Sparse dictionaries.** #12933 defers the ASCII scan and changes
ILIKE matching. Rank 21 still requests the ASCII check and reduces the
number of dictionary values evaluated. #12950 specializes 16-byte
FixedSizeBinary comparisons. Merged [#12400](https://github.com/apache/arrow-rs/pull/12400)
parameterized the string tests after #12950 closed. Another proposal,
[#12127](https://github.com/apache/arrow-rs/pull/12127), optimized expansion
after evaluation. Its author [closed it after DataFusion tests](https://github.com/apache/arrow-rs/pull/12127#issuecomment-6726602105).
For rank 21, seek a workload that meets the cutoffs. The original batch
of 8,192 keys backed by 40,000 values falls below both. The [39b2dd7 measurements](../../21-dictionary/measurements.json)
show a 0.072 ratio for LIKE with 524,288 values and 8,192 keys, but 1.460
for a distinct-key LIKE case with 256-byte values.

**22 · Binary casts.** #13012 replaces the `ArrayData` builder in
[`cast_byte_container`](https://github.com/apache/arrow-rs/blob/9556875e3fcdcbb3ec2295bca813cb944a7764fe/arrow-cast/src/cast/binary.rs#L115-L155).
Rank 22 changes FixedSizeBinary output and LargeUtf8 to BinaryView.
Its incremental version still needs `Buffer` and drops the unused
`ArrayData` import. The checker verifies byte equality to the selected
port after exactly three import-line changes and two diff-header updates.
The [39b2dd7 timings](../../22-casts/#release-measurements) include a
0.018 ratio for 128-byte fixed values cast to Binary without nulls and
1.127 with regular nulls. Neither ratio measures the import adjustment.

## Two builds on the actual PR heads

| Checkout | Applied locally | Results |
|---|---|---|
| #12235 at `1f5c3835` | [Dense child ranges](on-12235.diff) | 125 unit and eight documentation tests passed in `arrow-row`. All five new tests passed. |
| #13012 at `9556875e` | [Sliced sorting](../../../implementation/arrow-rs-sort-sliced/list-only/) and [binary cast adjustment](on-13012.diff) | 856 tests passed in `arrow-cast` and 285 in `arrow-ord`. |

These package runs had no failures or ignores. They used Rust 1.101.0,
each checkout's unchanged lockfile and separate worktrees. The older
draft specifies Rust 1.99.1. We tested it with the newer compiler.
The [package record](checks.log) lists the target totals. These are
local compatibility checks, separate from the selected main results.

For the first build, use the #12235 checkout with only the draft-specific
patch. For the second, use the #13012 checkout with both rank 1 patches
and the rank 22 import adjustment. Initialize the test submodules on
#13012. Run the corresponding commands from each checkout.

```bash
# PR 12235
cargo fmt -p arrow-row -- --check
cargo test --locked -p arrow-row --no-fail-fast
cargo clippy --locked -p arrow-row --lib --tests --no-deps -- -D warnings

# PR 13012
cargo fmt -p arrow-ord -p arrow-cast -- --check
cargo test --locked -p arrow-ord -p arrow-cast --no-fail-fast
cargo clippy --locked -p arrow-ord -p arrow-cast --lib --tests --benches -- -D warnings
```

## Reproduce the compatibility matrix

[Commit and input blob IDs](refs.json) identify 20 commit/path pairs.
[Results](apply.tsv) record the changed blobs or the first conflicting
hunk for each of 13 checks. From this directory, run `python3 -B verify.py`
to verify the saved inputs, patch identity and results offline. For the full
replay use `python3 -B verify.py --arrow "$ARROW_SOURCE"` with a local
Arrow clone containing those commits. The script reads Git objects directly
and applies patches only inside temporary directories.

To populate a disposable repository from the public project, use the
following commands. A moved PR head requires the original commit from
[refs.json](refs.json). The checker always uses the recorded commit IDs.

```bash
set -euo pipefail
arrow=$(mktemp -d)
git init -q --bare "$arrow"
git -C "$arrow" fetch --no-tags --depth=1 https://github.com/apache/arrow-rs.git \
  709214ce90abf4ac21c22e593b3a01e8f7be97d7:refs/heads/selected \
  refs/pull/{12235,12823,12933,12950,13012}/head
python3 -B verify.py --arrow "$arrow"
```
