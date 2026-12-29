# Arrow Rust · share values in binary and string casts

**Checkpoint · short inline values under review** · Rank 22 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Draft for discussion

Generate repeated offsets for non-null FixedSizeBinary to Binary or LargeBinary casts. Share the payload only when its visible length is nonzero and its reported capacity is nonzero and at most twice the visible bytes. External owners can retain more memory than the buffer reports. Otherwise copy the visible span. Inputs containing nulls keep the path that discards null payloads.

BinaryView casts can also reuse eligible non-inline fixed-size values and certain LargeUtf8 blocks. A shared block must be strictly smaller than `u32::MAX`. LargeUtf8 must have no nulls, cover the entire values buffer and contain only empty strings or values longer than 12 bytes. Even one nonempty inline value takes the builder path. Otherwise IPC would serialize that value in both the view and the shared block. The block must have a nonzero reported capacity at most twice the out-of-line payload. Inline values already fit in their views. A 32,768-row input with 32,767 twelve-byte strings and one thirteen-byte string therefore needs only thirteen payload bytes. Our earlier experimental average-width guard would retain all 393,217 bytes. The upstream builder keeps only the 13 payload bytes. The builder handles partial inputs, arrays with nulls and all-inline inputs and any block outside the size or reported-capacity bounds.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The `arrow-cast` suite passed 499 tests including doc tests. Focused Clippy passed. Tests cover both offset widths, null payloads, tiny slices, empty arrays and view limits. Synthetic offsets check the boundary without a 4 GiB allocation. A single valid LargeUtf8 value at least `u32::MAX` bytes long returns an error before the builder can panic. A larger total across multiple valid rows is allowed. Null rows are ignored, including sliced validity masks.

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

The [earlier measurements](earlier-measurements.json) predate the retention
guards. The [new run](measurements.json) uses two sets of six alternating
process pairs on the same CPU. The revised [probe](probe.rs)
covers 36 timing cases, 34 retained sizes and two payload counts.
Retained sizes use `get_array_memory_size` after dropping the input.
This is Arrow's array memory estimate. It does not measure process RSS
or the lifetime of external allocations. The three-row inputs include
ordinary slices and separate rewrapped text blocks. The latter contribute
timings only. Empty slices contribute memory estimates only.

All 34 retained size estimates were stable for each build. Three fell,
six rose and 25 were unchanged. Neither build retained the entire
4 MiB parent of a three-row or empty slice. For three 128-byte values
from a five-row input, the FixedSizeBinary to BinaryView result fell
from 16,544 to 800 bytes. Binary rose from 648 to 824. For the same
selection from a 4 MiB parent, Binary fell to 568 bytes and BinaryView
stayed at 16,544. Both mostly inline text workloads retained just 13
out-of-line payload bytes in each version.

Each timing is the median of five batch means per process, including
output disposal. Median times fell in 25 of 36 comparisons, with 12
improving in every pair. The table shows median paired elapsed-time
ratios. Eight of the 24 processes used less than 98% of elapsed time
on CPU. All observations were retained.

| Input | Output | Revised / original | Faster pairs |
|---|---|---:|---:|
| Fixed, 128 bytes, no nulls | Binary | 0.015 | 12/12 |
| Fixed, 128 bytes, no nulls | LargeBinary | 0.028 | 12/12 |
| Fixed, 128 bytes, no nulls | BinaryView | 0.928 | 10/12 |
| Fixed, 128 bytes, random nulls | BinaryView | 1.132 | 1/12 |
| Fixed, 8 bytes, no nulls | BinaryView | 1.373 | 1/12 |
| Fixed, 8 bytes, random nulls | BinaryView | 1.202 | 0/12 |
| Fixed, 12 bytes, no nulls | BinaryView | 1.368 | 0/12 |
| LargeUtf8, 128 bytes, no nulls | BinaryView | 0.682 | 11/12 |
| LargeUtf8, three 128-byte values from 4 MiB | BinaryView | 0.949 | 10/12 |

## Owner decision

Short fixed-width values converting to BinaryView were slower in 35
of 36 pairs across the three inline cases. Check whether constructing
inline views directly recovers that cost. Review inputs with nulls
separately and keep the wire-size and hidden-payload controls.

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
```
