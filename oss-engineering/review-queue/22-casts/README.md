# Arrow Rust · share values in binary and string casts

**Ready for owner review** · Rank 22 · [All contributions](../HANDOFF.md) · [30 December port](current/casts.diff) · [Original patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Current Arrow checkout

Use [casts.diff](current/casts.diff) on [Arrow Rust
709214c](https://github.com/apache/arrow-rs/tree/709214ce90abf4ac21c22e593b3a01e8f7be97d7).
Upstream parameterized the binary cast tests. The original test hunk no
longer applies. The port preserves the new upstream cases and has exactly
the same added and removed lines as the original patch.

[All 856 tests passed](current/checks.log), including 11 new tests.
Clippy passed. The IPC, timing and instruction results below were measured
on the original pin. To replay the port, set `CASE` to this package's
absolute path and run in a clean checkout at the linked commit.

```bash
set -euo pipefail
git submodule update --init
git apply --check --whitespace=error "$CASE/current/casts.diff"
git apply --whitespace=error "$CASE/current/casts.diff"
cargo test --locked -p arrow-cast
cargo clippy --locked -p arrow-cast --lib --tests -- -D warnings
```

## Draft for discussion

Generate repeated offsets for non-null FixedSizeBinary to Binary or LargeBinary casts. Share the payload only when its visible length is nonzero and its reported capacity is nonzero and at most twice the visible bytes. External owners can retain more memory than the buffer reports. Otherwise copy the visible span. Inputs containing nulls keep the path that discards null payloads.

For FixedSizeBinary to BinaryView, write widths 0 through 12 directly
into the views. Null rows get a zero view. Copy only the selected
validity bits, so a small slice can release the original bitmap. Wider
values can share a single eligible block if no rows are null. Other wide
cases keep the builder.

LargeUtf8 to BinaryView can reuse certain blocks. A shared block must be strictly smaller than `u32::MAX`. LargeUtf8 must have no nulls, cover the entire values buffer and contain only empty strings or values longer than 12 bytes. Even one nonempty inline value takes the builder path. Otherwise IPC would serialize that value in both the view and the shared block. The block must have a nonzero reported capacity at most twice the out-of-line payload. Inline values already fit in their views. A 32,768-row input with 32,767 twelve-byte strings and one thirteen-byte string therefore needs only thirteen payload bytes. Our earlier experimental average-width guard would retain all 393,217 bytes. The upstream builder keeps only the 13 payload bytes. For LargeUtf8 the builder handles partial inputs, arrays with nulls,
all-inline inputs and blocks outside the size or reported-capacity
bounds. The fallback passes each valid `&str` directly to the byte
builder. Its `AsRef<[u8]>` conversion preserves the same bytes.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The `arrow-cast` suite passed 500 tests including doc tests. The new test
checks all 13 inline widths on a slice starting between bitmap byte
boundaries, including a null and a dropped parent. Focused Clippy passed. Tests cover both offset widths, null payloads, tiny slices, empty arrays and view limits. Synthetic offsets check the boundary without a 4 GiB allocation. A single valid LargeUtf8 value at least `u32::MAX` bytes long returns an error before the builder can panic. A larger total across multiple valid rows is allowed. Null rows are ignored, including sliced validity masks.

### Buffer ownership and IPC

The [IPC check](oracle.rs) checks buffer identity and reads the output
after dropping the input. The fixture covers widths 0, 12, 13 and 32,
and capacities one byte below, at and one byte above twice the visible
length. The hidden-byte test changes bytes outside a slice and under
nulls, then compares two serialized streams **within the same build**.

The four mixed LargeUtf8 inputs have byte widths (11, 12, 13),
(12, 12, 13), (12, 12, 23) and (12, 12, 24). Each has nonempty inline
strings. The updated rule uses the builder even in the last case, where
the earlier two-to-one test alone allowed sharing.

The [wire fixture](wire.rs) and [comparison script](compare-wire.py)
check 13 layouts with 262,159 rows per build. They check logical round
trips and compare out-of-line payload sizes, reported capacity, sharing
and uncompressed IPC lengths across builds. They do not require the two
versions to produce identical streams.

The candidate passed 200 cast and IPC round trips. It shared 40 buffers
and copied or rebuilt 160. All 90 hidden-byte comparisons produced
identical streams. The four additional mixed-width inputs passed without
sharing. In the [13-layout comparison](wire-comparison.csv), four layouts
shared after the change. A 13-byte block shared at reported capacities 13
and 26 and fell back at 27. The two-to-one rule only controls sharing. With capacity 27 the 13-byte fallback payload occupied a 16,384-byte block in both builds. IPC sizes fell by 128 bytes for the all-wide
and all-thirteen layouts and stayed unchanged in the other 11. See the
[original](base-wire.csv) and [revised](after-wire.csv) records.

### Release measurements

The [probe](probe.rs) covers 36 timings, 34 retained sizes and two
out-of-line payload counts. Each timing is the median of five batch
means in microseconds per cast, including output disposal. The
[final run](measurements.json) comprises two groups of six alternating
process pairs on CPU 3. Ratios are medians of the 12 paired times.
A ratio below 1 favors the revision. The last column repeats the
original executable on both sides in six separate [control
pairs](baseline-control-measurements.json).

| Input | Output | Revised / original | Faster pairs | Original / original |
|---|---|---:|---:|---:|
| Fixed, 128 bytes, no nulls | Binary | 0.018 | 12/12 | 1.212 |
| Fixed, 128 bytes, no nulls | LargeBinary | 0.020 | 12/12 | 1.176 |
| Fixed, 128 bytes, no nulls | BinaryView | 0.797 | 9/12 | 1.117 |
| Fixed, 128 bytes, regular nulls | Binary | 1.127 | 3/12 | 0.977 |
| Fixed, 128 bytes, regular nulls | BinaryView | 1.031 | 5/12 | 1.360 |
| Fixed, 128 bytes, random nulls | Binary | 1.124 | 2/12 | 1.252 |
| Fixed, 128 bytes, random nulls | LargeBinary | 1.081 | 2/12 | 1.135 |
| Fixed, 128 bytes, random nulls | BinaryView | 0.979 | 6/12 | 1.182 |
| Fixed, 8 bytes, no nulls | BinaryView | 0.710 | 10/12 | 0.948 |
| Fixed, 8 bytes, random nulls | BinaryView | 0.677 | 11/12 | 1.015 |
| Fixed, 12 bytes, no nulls | BinaryView | 0.525 | 11/12 | 1.187 |
| LargeUtf8, 128 bytes, no nulls | BinaryView | 0.455 | 11/12 | 1.160 |
| LargeUtf8, three 128-byte values from 4 MiB | BinaryView | 1.003 | 6/12 | 0.953 |

Median times fell in 29 of 36 cases. The median fell in both groups
of six in 26 cases. Nine improved in every pair. Short fixed values
converted to BinaryView faster in 32 of the 36 pairs across the three
inline cases. Fixed inputs with 128-byte values and nulls warrant
separate review. Those Binary and LargeBinary paths still use the builder.

The [stability table](stability.csv) reports each half, both builds and
the control. In 17 of 36 controls, the median ratio differed from 1 by
more than 10% even with the same executable. In the final comparison
18 of 24 processes used less than 98% of elapsed time on CPU. Treat
small timing differences as inconclusive. The [preliminary
run](preliminary-measurements.json) used the same executables while
other builds were active. Its 35 lower medians include large changes
in the baseline alone. The final run started after the builds finished.
All pairs are preserved separately.

### Instruction counts

We also counted guest instructions for eight casts and output drops
per case under [Callgrind](ir/). The [36 counts](ir/counts.csv) repeated
exactly for each build. A separate [Cargo replay](ir/cargo-replay.log)
reproduced all 144 counts across the four launches. The revision used
fewer instructions in 31 cases and more in five. All five increases were conversions from
FixedSizeBinary to BinaryView. The largest was 9.81% at width 13.
Dense eight-byte inputs used 1.59% more instructions even though their
median elapsed time fell. Instruction counts and elapsed time capture
different costs.

### Memory and earlier versions

Retained sizes use `get_array_memory_size` after dropping the input.
They measure Arrow's estimate for each array. They exclude process RSS
and the lifetime of external allocations. Three-row inputs include
ordinary slices and separately rewrapped text blocks. Rewrapped blocks
contribute timings only. Empty slices contribute memory estimates only.

All 34 retained size estimates were stable within each build. Three
fell, eight rose and 23 were unchanged. Neither build retained the
entire 4 MiB parent of a three-row or empty slice. The two three-row
BinaryView outputs for eight-byte fixed inputs rose from 160 to 176
bytes. For three 128-byte values from a five-row input, BinaryView
fell from 16,544 to 800 bytes and Binary rose from 648 to 824. For
the same selection from a 4 MiB parent, Binary fell to 568 bytes and
BinaryView stayed at 16,544. Both mostly inline text workloads kept
just 13 out-of-line payload bytes in each version.

- The [initial measurements](earlier-measurements.json) predate the
  retention guards.
- The [guarded version](https://github.com/GODOSTROYER/Oss/tree/838bc2460d1db46834c18ddd84e66fe1b3567c31/oss-engineering/review-queue/22-casts)
  fixed retention and IPC growth. Its [measurements](strict-measurements.json)
  showed slower short fixed-to-view casts in 35 of 36 pairs.
- An [intermediate variant](inline-measurements.json) built inline views
  directly but passed `text.as_bytes()` to the LargeUtf8 fallback. It
  improved short fixed-to-view casts in 33 of 36 pairs. The final patch
  passes `text` directly. The compiler may generate different code for
  these generic calls. Separate runs cannot isolate that effect.
  The full alternative patch is `inline-as-bytes.patch` in
  [checks.zip](checks.zip). Apply it to the same original checkout
  in place of the main patch when comparing the variants.

## Owner decision

Review reuse of dense binary payloads and direct inline construction
separately. Weigh the 16-byte increase on small inline outputs against
the lower times on the larger inline inputs. Keep the hidden-payload
and wire-size checks. Repeat wide nullable cases on a quiet host before
making a speed claim for those workloads.

## Replay

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
set -euo pipefail
(
  cd "$AFTER"
  mkdir -p arrow/examples
  cp "$CASE/oracle.rs" arrow/examples/check_cast_buffers.rs
  CARGO_TARGET_DIR="$OUT/after-target" CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64 cargo run --locked --release -p arrow --features ipc --example check_cast_buffers
  cargo test --locked -p arrow-cast
  cargo clippy --locked -p arrow-cast --lib --tests -- -D warnings
)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
  tree="$OUT/$side"
  mkdir -p "$tree/arrow-cast/examples" "$tree/arrow/examples"
  cp "$CASE/wire.rs" "$tree/arrow/examples/check_cast_wire.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo run --locked --release -p arrow --features ipc --example check_cast_wire) > "$OUT/$side-wire.csv"
  cp "$CASE/probe.rs" "$tree/arrow-cast/examples/queue_22.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-cast --example queue_22)
done
python3 "$CASE/compare-wire.py" "$OUT/base-wire.csv" "$OUT/after-wire.csv" > "$OUT/wire-comparison.csv" 2> "$OUT/wire-check.log"
cat "$OUT/wire-check.log"
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_22" "$OUT/after-target/release/examples/queue_22" --cpu 3 --rounds 12
python3 -B "$CASE/check.py" "$OUT/measurements.json"
base="$OUT/base-target/release/examples/queue_22"
python3 -B "$CASE/../paired.py" "$OUT/baseline-control-measurements.json" "$base" "$base" --cpu 3 --rounds 6
python3 -B "$CASE/stability.py" "$OUT/measurements.json" "$OUT/baseline-control-measurements.json" > "$OUT/stability.csv"
```
