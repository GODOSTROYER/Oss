# Arrow Rust · share values in binary and string casts

**Checkpoint · release comparison pending** · Rank 22 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Draft for discussion

Generate repeated offsets for non-null FixedSizeBinary to Binary or LargeBinary casts. Share the payload only when its visible length is nonzero and its reported capacity is nonzero and at most twice the visible bytes. External owners can retain more memory than the buffer reports. Otherwise copy the visible span. Nullable inputs keep the path that discards null payloads.

BinaryView casts can also reuse eligible non-inline fixed-size values and certain LargeUtf8 blocks. A shared block must be strictly smaller than `u32::MAX`. LargeUtf8 must have no nulls, cover the entire values buffer and average more than 12 bytes per row. Sharing also requires the reported capacity to be at most twice the out-of-line payload. Inline values already fit in their views. A 32,768-row input with 32,767 twelve-byte strings and one thirteen-byte string therefore needs only thirteen payload bytes. The old average-width check alone would retain all 393,217 bytes. The builder handles partial, nullable and all-inline inputs and any block outside the size or reported-capacity bounds.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The `arrow-cast` suite passed 498 tests including doc tests. Focused Clippy passed. Tests cover both offset widths, null payloads, tiny slices, empty arrays and view limits. Synthetic offsets check the boundary without a 4 GiB allocation. A single valid LargeUtf8 value at least `u32::MAX` bytes long returns an error before the builder can panic. A larger total across multiple valid rows is allowed. Null rows are ignored, including sliced validity masks.

The [IPC check](oracle.rs) exercised 200 casts and stream round trips on the revised x86-64 debug build. It checked buffer identity and read the output after dropping the input. Forty cases shared storage and 160 did not. All 90 pairs produced byte-identical streams after changing bytes outside the slice and under nulls. Fixtures cover widths 0, 12, 13 and 32 and capacities one byte below, at and one byte above twice the visible length. Four more mixed-width LargeUtf8 streams round-tripped. Widths 12, 12 and 24 shared a block. Widths 12, 12 and 23 fell back, as did the two cases with a single 13-byte non-inline value. The local run used `rustc` to link the unchanged IPC code to the candidate's cached dependencies.

The [earlier measurements](measurements.json) predate the buffer retention guards. A new paired run is pending. The [probe](probe.rs) times large inputs and selected three-row slices. It separately measures retention after dropping the input. Empty slices only measure retention. Two mostly inline layouts report attached payload bytes as well.

## Owner decision

Review the two-to-one capacity bound and the cost of fallback copies. Include tiny slices, nullable and short fixed inputs, and a LargeUtf8 slice in the release comparison.

## Replay

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
(
  cd "$AFTER"
  mkdir -p arrow/examples
  cp "$CASE/oracle.rs" arrow/examples/check_cast_buffers.rs
  cargo run --locked -p arrow --features ipc --example check_cast_buffers
  cargo test --locked -p arrow-cast
  cargo clippy --locked -p arrow-cast --lib --tests -- -D warnings
)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
  tree="$OUT/$side"
  mkdir -p "$tree/arrow-cast/examples"
  cp "$CASE/probe.rs" "$tree/arrow-cast/examples/queue_22.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-cast --example queue_22)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_22" "$OUT/after-target/release/examples/queue_22" --cpu 3
```
