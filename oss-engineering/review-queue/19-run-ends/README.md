# Arrow Rust · seek to the first overlapping run

**Paused handoff · rank 19 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip) · [Measurements](measurements.json)

Upstream base [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd).

## Evidence at the pause

113 package tests passed, including doc tests. Focused Clippy passed. The implementation uses a partition point for arbitrary nonzero starts. One-element extension at 8,192 runs had a paired time ratio near 0.01. Whole-array extension at 1,024 runs measured 2.52. The small cases were also slower.

## Remaining work

Repeat the whole-array and small-input controls before accepting the search overhead. Check arbitrary extension order, offsets inside a run, empty ranges, null values and run-end overflow. Independent implementation, test and benchmark reviews remain outstanding.

## Resume

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
(
  cd "$AFTER"
  cargo test --locked -p arrow-data
  cargo clippy --locked -p arrow-data --lib --tests -- -D warnings
)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
  tree="$OUT/$side"
  mkdir -p "$tree/arrow-array/examples"
  cp "$CASE/probe.rs" "$tree/arrow-array/examples/queue_19.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-array --example queue_19)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_19" "$OUT/after-target/release/examples/queue_19" --cpu 3
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
