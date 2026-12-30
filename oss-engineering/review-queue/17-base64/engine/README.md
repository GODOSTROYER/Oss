# Arrow Rust · size Base64 decode storage from output groups

[Reproducer](regression.diff) · [Main fix](decode.diff) · [Adaptation for PR 12910](on-12910.diff) · [Checks](checks.log) · [Row oracle](../oracle/)

For 64 rows of `Zm9v`, the built-in standard decoder produces 192 bytes
of `foo`. Both starting implementations reserve 256 bytes. The change
reserves 194 and exposes only the 192 decoded bytes. It rounds once
for the array and allows up to two extra bytes for a partial last group
across row boundaries. The decoder still processes each row separately.
A very short input can reserve more space than before.

A fresh checkout reproduced all four CSVs for the two revisions and
all three instruction-count tables byte for byte.

## Choose one implementation

| Checkout | Apply, in order |
|---|---|
| [Arrow main 709214c](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7) | [Tests](regression.diff), then [main fix](decode.diff) |
| [PR 12910 at eb00348](https://github.com/apache/arrow-rs/tree/eb003485ece4d86c3466ca8c78d35ae87b79927a) | [Tests](regression.diff), then [PR adaptation](on-12910.diff) |

The two implementations are alternatives for the same concern. The
[open pull request](https://github.com/apache/arrow-rs/pull/12910)
optimizes nulls and slices. Its visible-size calculation exposes a
short-buffer case that a large retained parent can mask. The adaptation
preserves that PR's choice of visible bytes. The main fix continues to
size from the full input buffer. A slice may still reserve substantially
more than its visible data. Both return only the initialized result
through `value_data()`, retaining excess capacity in the allocation.
Neither changes the encoder.

## Why two bytes suffice

Let `p` be the number of input symbols in earlier successfully decoded
rows and `t` the number in the current row. The earlier rows wrote at
most `floor(3p/4)` bytes in total. The
[DecodeEstimate contract](https://docs.rs/base64/0.23.1/base64/engine/trait.DecodeEstimate.html#tymethod.decoded_len_estimate)
allows up to `3 ceil(t/4)` bytes of workspace for this row. This applies
before we know whether its last group is valid. If `N` covers both parts,

`floor(3p/4) + 3 ceil(t/4) ≤ 3 ceil(N/4) + 2`.

To see this, write `p = 4a + r` with `0 ≤ r < 4`. The earlier output
uses at most `3a + 2` bytes, and `ceil(N/4) ≥ a + ceil(t/4)`. The
extra two are sometimes necessary. With `["eHg", "A"]`, the first row
writes two bytes, and the next can require three. Rounding the four
input symbols together reserves only three. Empty input and one-row
arrays do not need extra bytes.

## What to check

The [tests](regression.diff) exercise two settings.

- The built-in engines check dense allocation size and the visible
  buffer length of a nullable unpadded result. On the PR, truncation is
  already present and only the capacity check should fail.
- A deliberately strict wrapper first requires the full conservative
  estimate. The input `eA` decodes to `x` but this wrapper requests three
  bytes. It also requests three before reporting malformed `A` or `AB`.
  It exercises the budget under a stronger requirement than the
  built-in engines impose.

The [method documentation](https://docs.rs/base64/0.23.1/base64/engine/trait.Engine.html#method.decode_slice)
mentions the estimate. The [0.22.0 release notes](https://docs.rs/crate/base64/0.23.1/source/RELEASE-NOTES.md)
and [exact-size tests](https://docs.rs/crate/base64/0.23.1/source/src/engine/tests.rs#1471-1525)
in the pinned dependency support exact output sizes. The wrapper failures
are synthetic. They do not establish a decoding defect in the dependency.

The [larger check](../oracle/) covers
both offset widths, direct and strict engines, full buffers, nulls,
slices and malformed data. The built-in engines in these fixtures
never encountered a short output buffer. The fixture frequencies do not describe user data.

## Replay

Use Rust 1.101.0, Python 3.10+, Git and the [Arrow prerequisites](../../HANDOFF.md#arrow-rust-replays).
Use a disposable worktree at exactly one of the revisions in the table,
set `HERE` to this directory and select `FIX=decode.diff` or
`FIX=on-12910.diff` to match the checkout. From the root of that worktree,

```bash
git apply --whitespace=error "$HERE/regression.diff"
cargo test --locked -p arrow-cast --test base64
```

Expect five failures on main, or four on the PR with the null-output test passing. Then run

```bash
git apply --whitespace=error "$HERE/$FIX"
git diff --check
cargo fmt --all -- --check
cargo test --locked -p arrow-cast --no-fail-fast
cargo clippy --locked -p arrow-cast --lib --tests -- -D warnings
```

The [recorded package runs](checks.log) used Rust 1.101.0 for both
test suites. The selected main passed all 850 tests and the PR adaptation
passed 498. The PR pins Rust 1.100.1, which passed formatting and strict
Clippy including dependencies. Clippy 1.101.0 flagged an existing
`as_slice()` in the PR's unchanged `arrow-array` dependency. The same
compiler passed strict Clippy on `arrow-cast` with `--no-deps`. Use each
checkout's own toolchain for the full lint command above.

For the four-way check, supply an Arrow repository containing both
commits. The script reads Git objects and creates disposable source
trees and a private build directory. It compares every CSV row. The
optional `--profile` requires Linux x86-64 with Valgrind, Callgrind
headers and a C compiler. For a custom installation, set
`VALGRIND_INCLUDE` to the directory containing `valgrind/callgrind.h`.

```bash
bash "$HERE/replay.sh" "$ARROW" "$OUT/new" --profile
python3 -B "$HERE/../oracle/check.py"
python3 -B "$HERE/counts.py"
```

## Instruction counts

[Driver](profile.rs) · [Results](counts.csv) · [Checker](counts.py)

The harness validates decoded bytes against per-row decoding, then
counts four calls per input on the main branch before and after the fix.
Compilation uses release mode with optimization level 2, 64 codegen units
and no incremental build. The two pairs alternate order. The record
includes allocated output capacity and Callgrind guest instructions.
These counts depend on the compiler, target and allocator.

The output buffer had less capacity in all six workloads. On 4,096
dense rows it fell from 262,144 to 196,610 bytes for 196,608 decoded
bytes. An eight-row slice still reserved 786,434 bytes for 1,536
decoded bytes because main sizes the output from the parent buffer.

### Sensitivity to allocator settings

On Linux x86-64 with glibc 2.41 and Valgrind 3.28.1, changing the
`MALLOC_MMAP_THRESHOLD_` setting reversed the direction of one comparison.
The table shows the ratio of instructions after the change to instructions
before it. Each count repeated exactly in both runs at the given setting.

| Threshold in bytes | Dense | Half null | Variable lengths |
|---:|---:|---:|---:|
| [65,536](counts-65536.csv) | 1.00001 | 1.00001 | 1.00000 |
| [131,072](counts.csv) | 1.00001 | 1.00001 | 1.06382 |
| [262,144](counts-262144.csv) | 1.03959 | 1.07342 | 0.98353 |

The variable-length case moved from 171,098 to 128,327 bytes of output
capacity, crossing the middle threshold. The dense and half-null cases
crossed the highest setting. The largest observed increase was 7.34%
in the half-null case. These instruction counts include the allocator.
Treat this as a storage tradeoff. It does not establish a speedup or a
reduction in peak resident memory.

Run the [threshold check](thresholds.sh) once after `replay.sh --profile`
to reuse the same binaries at the other two settings. It verifies the
binary hashes and writes two additional CSVs in the replay directory.

```bash
bash "$HERE/thresholds.sh" "$OUT/new"
for limit in 65536 262144; do
    python3 -B "$HERE/counts.py" --saved "$HERE/counts-$limit.csv"
done
```

AI assistance was used to implement, test and document this proposal.
Coordinate with the author before suggesting either change upstream.
