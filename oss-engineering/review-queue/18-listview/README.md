# Arrow Rust · trim ListView children before concatenation

**Paused handoff · rank 18 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip) · [Measurements](measurements.json)

Upstream base [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd).

## Evidence at the pause

650 package tests passed, including doc tests. Focused Clippy passed. The 32-piece case reduced retained Int32 child elements from 8,388,608 to 262,144. It ran faster in all six pairs. The two-piece case ran slower in four pairs and eight pieces gave mixed results. A sparse span can still pin unused values.

## Remaining work

Review the [untested offset-limit and run-end cases](proposals/extra-tests.rs). Compare compact, random and broad overlapping spans using the [unrun alternative probe](proposals/controls.rs). Keep its output separate. Verify empty and null rows and overflow when rebasing offsets.

## Resume

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
(
  cd "$AFTER"
  cargo test --locked -p arrow-select
  cargo clippy --locked -p arrow-select --lib --tests -- -D warnings
)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
  tree="$OUT/$side"
  mkdir -p "$tree/arrow-select/examples"
  cp "$CASE/probe.rs" "$tree/arrow-select/examples/queue_18.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-select --example queue_18)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_18" "$OUT/after-target/release/examples/queue_18" --cpu 3
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
