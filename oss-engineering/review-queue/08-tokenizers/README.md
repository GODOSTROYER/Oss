# Tokenizers · release oversized temporary buffers

**Paused handoff · rank 8 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip) · [Measurements](measurements.json)

Upstream base [cf454e3fe7a72d5605b421c119a9ad437417284c](https://github.com/huggingface/tokenizers/tree/cf454e3fe7a72d5605b421c119a9ad437417284c).

## Evidence at the pause

Default and minimal runs each passed 234 tests. The all-features run passed 297. Each run ignored one test. All-features Clippy passed. In the split-input case, allocator-tracked live bytes after a short input fell from about 24.8 MB to 5.9 MB. After drop, both tracked about 2.1 MB, while process RSS was higher with the candidate in every pair.

## Remaining work

Separate scratch retention from whole-process RSS. Review the threshold per pooled buffer, geometric growth, allocator behavior, cold allocations after a large input and the repeated-long-input throughput tradeoff. The [probe lock](probe.lock) belongs to the local experiment only.

## Resume

Use the [checkout instructions](../README.md#replay) first. Use Linux for the RSS controls, Rust 1.101.0 and separate Cargo targets.

```bash
(
  cd "$AFTER/tokenizers"
  cargo test --locked -p tk-encode --lib
  cargo test --locked -p tk-encode --lib --no-default-features
  cargo test --locked -p tk-encode --lib --all-features
  cargo clippy --locked -p tk-encode --lib --tests --all-features -- -D warnings
)
export CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64 CARGO_PROFILE_RELEASE_OPT_LEVEL=2
for side in base after; do
  bash "$CASE/prepare.sh" "$OUT/$side" "$OUT/$side-probe"
  cp "$CASE/probe.lock" "$OUT/$side-probe/Cargo.lock"
  cargo build --locked --release --manifest-path "$OUT/$side-probe/Cargo.toml"
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-probe/target/release/heapattr" "$OUT/after-probe/target/release/heapattr"
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
