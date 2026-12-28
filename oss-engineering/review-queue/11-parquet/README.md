# Parquet · index wide dictionary pages

**Paused handoff · rank 11 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip) · [Measurements](measurements.json)

Upstream base [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd).

## Evidence at the pause

2,442 package tests passed, including doc tests. Focused Clippy passed. Nine cases were ignored. The release probe includes 24 cases. The 256 KiB binary full-read ratio was 0.51, but the 1 KiB full-read ratio was 2.00 and the uncompressed 64-byte UTF-8 full-read ratio was 1.42. The plain-page control also varied substantially.

## Remaining work

Rerun the 64-byte cutoff, variable widths, hot entry, skip and full-read controls on an idle CPU. Revisit the threshold or restrict the change if the regressions persist. Preserve invalid UTF-8 rejection even for unreferenced entries. Check [the dictionary dossier](../../research/dossiers/arrow-rs-parquet-dict.md) for prior work.

## Resume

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

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
