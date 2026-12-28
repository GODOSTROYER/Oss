# Arrow Rust · skip hidden Base64 payloads

**Paused handoff · rank 17 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip) · [Measurements](measurements.json)

Upstream base [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd).

## Evidence at the pause

490 package tests passed, including doc tests. Focused Clippy passed. For 1 in 32 non-null values with 1,024-byte slots, returned encode buffer capacity fell from 5,603,328 to 175,104 bytes. Sliced decode fell from 1,048,576 to 2,048 bytes. These are output capacities. Sliced encode was slower in four of six pairs.

## Remaining work

Check a strict custom engine requesting three bytes for a two-byte unpadded slice. Review [unrun regression suggestions](proposals/extra-tests.rs) before integrating them. Include randomized lengths and masks, compact nulls and a minify control. Ask the reporter about ownership of [issue 11082](https://github.com/apache/arrow-rs/issues/11082).

## Resume

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
(
  cd "$AFTER"
  cargo test --locked -p arrow-cast
  cargo clippy --locked -p arrow-cast --lib --tests -- -D warnings
)
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64
for side in base after; do
  tree="$OUT/$side"
  mkdir -p "$tree/arrow-cast/examples"
  cp "$CASE/probe.rs" "$tree/arrow-cast/examples/queue_17.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-cast --example queue_17)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_17" "$OUT/after-target/release/examples/queue_17" --cpu 3
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
