# Arrow Rust · limit dictionary work for scalar predicates

**Paused handoff · rank 21 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip)

Upstream base [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd).

## Evidence at the pause

836 package tests passed, including doc tests. Focused Clippy passed. The comparison and string suites passed. The paired release build stopped before any validated timing file was produced.

## Remaining work

Complete both release builds before making performance claims. Compare repeated long strings, scattered keys and workloads near the sparse threshold. Check the cost of normalizing keys versus a dictionary-wide bitmask. Include null keys, null values, LIKE patterns and scalar comparisons in both directions.

## Resume

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
(
  cd "$AFTER"
  cargo test --locked -p arrow-ord -p arrow-string
  cargo clippy --locked -p arrow-ord -p arrow-string --lib --tests -- -D warnings
)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
  tree="$OUT/$side"
  mkdir -p "$tree/arrow/examples"
  cp "$CASE/probe.rs" "$tree/arrow/examples/queue_21.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow --example queue_21)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_21" "$OUT/after-target/release/examples/queue_21" --cpu 3
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
