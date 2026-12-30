# Parquet · allocate dictionary indices on first use

**Ready for owner review** · Rank 11 · [All contributions](../HANDOFF.md) · [Selected patch](index/scratch.diff) · [Tests and measurements](index/)

**Original source** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

The [package run](index/checks.log) passed 2,440 tests with nine ignored.
The same seven targets matched by name and status in the [combined
workspace](../ARROW.md). Strict package Clippy, formatting and spelling
passed.

## Draft for owner review

The [new patch](index/) changes how the Parquet reader buffers dictionary
indices. It waits for the first read, then reserves at most 1,024 indices,
bounded by the number that the page can still supply. Skipping an entire
page needs no index buffer. The decoder still checks trailing runs within
the original refill boundary. This matters for malformed data.

On 65,536 binary rows in 64-row dictionary pages the reader requested
3,932,160 fewer allocation bytes. For larger pages it can request the
same amount as before. The decoder itself grew by eight bytes on this
machine. Review that tradeoff and check representative files before
proposing the change. The measurements support an allocation claim only.

[PR #12947](https://github.com/apache/arrow-rs/pull/12947) focuses on
materializing dictionary values. The selected change works on a separate
file. Discuss it with the author and maintainers of
[issue #11303](https://github.com/apache/arrow-rs/issues/11303).
AI assistance was used for code, tests, measurements and this draft.

## Earlier wide-page comparison

[Original patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

Keep this experiment separate from the selected change.

For [Arrow Rust #11303](https://github.com/apache/arrow-rs/issues/11303), this experiment uses the page itself as the backing store for wide PLAIN byte-array dictionaries. It records one offset per entry plus an end offset, then copies selected values into the output. Dictionaries averaging less than 64 bytes of payload per entry and pages larger than `i32::MAX` retain the compact path. Every referenced and unreferenced UTF-8 value is still validated. The index saves an intermediate payload copy but requires a page scan and retains the page while the dictionary is in use.

AI assistance was used for the implementation, tests, measurements and draft.

### Wide-page results

The Parquet package passed 2,442 tests including doc tests with nine ignored. Focused Clippy passed. Regression cases cover the width boundary, both offset widths, skip and read, an unused malformed string, truncation and an invalid dictionary key.

Six more paired release runs covered 24 workloads. Reading just two rows from an uncompressed 64-byte UTF-8 dictionary was slower in all six pairs, with a median after/base time ratio of 1.57. The nullable, variable-width UTF-8 full scan was also slower in all six pairs (1.17). The 64-byte binary two-row case was faster throughout (0.39). The binary 1 KiB full scan moved from 2.00 in the [first run](earlier-measurements.json) to 0.85 on the repeat. The shared machine produced wide timing variation even on the unchanged plain-page control. The evidence does not support a general speed claim.

### Why keep the earlier experiment separate

[PR #12947](https://github.com/apache/arrow-rs/pull/12947) already addresses binary dictionary decoding. Coordinate with its author and maintainers before any further work. Keep this comparison for its cutoffs and validation cases. The repeated UTF-8 regressions argue against submitting this combined patch. See the [earlier investigation](../../research/dossiers/arrow-rs-parquet-dict.md).

### Replay the earlier experiment

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
(
  cd "$AFTER"
  cargo test --locked -p parquet
  cargo clippy --locked -p parquet --lib --tests -- -D warnings
)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
  tree="$OUT/$side"
  mkdir -p "$tree/parquet/examples"
  cp "$CASE/probe.rs" "$tree/parquet/examples/queue_11.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p parquet --example queue_11)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_11" "$OUT/after-target/release/examples/queue_11" --cpu 3
```
