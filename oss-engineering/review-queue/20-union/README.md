# Arrow Rust · encode referenced spans of dense union children

**Paused handoff · rank 20 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip) · [Measurements](measurements.json)

Upstream base [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd).

## Evidence at the pause

138 package tests passed, including doc tests. Focused Clippy passed. The repeated-offset case with 128 groups measured about 4.38 MB of allocation against 296.5 MB originally. Near-full input increased the measured bytes by about 5.3%. Dense union children may have repeated or out-of-order offsets.

## Remaining work

Review the extra type-ID pass, sparse and nullable dictionary children, boundary slices and unused child validation. Repeat the near-full control on an idle host. Compare output bytes and row ordering and decide how much fixed overhead is acceptable.

## Resume

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
(
  cd "$AFTER"
  cargo test --locked -p arrow-row
  cargo clippy --locked -p arrow-row --lib --tests -- -D warnings
)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
  tree="$OUT/$side"
  mkdir -p "$tree/arrow-row/examples"
  cp "$CASE/probe.rs" "$tree/arrow-row/examples/queue_20.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-row --example queue_20)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_20" "$OUT/after-target/release/examples/queue_20" --cpu 3
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
