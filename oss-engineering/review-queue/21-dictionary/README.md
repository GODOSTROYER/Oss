# Arrow Rust · limit dictionary work for scalar predicates

**Checkpoint · release comparison pending** · Rank 21 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Draft for discussion

A short slice can retain a large dictionary. Scalar predicates can spend more time computing a result for every dictionary entry than for the few referenced by the slice.

For scalar comparisons, this patch normalizes keys when the dictionary contains at least 1,024 entries and the entry count is at least the row count times the number of bits in `usize`. It leaves run-end expansion on the existing path. For scalar string predicates the minimum is 1,024 entries and eight times the key count. Those predicates iterate original keys, caching results by key for strings longer than 256 bytes. The two thresholds reflect different temporary storage costs.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The `arrow-ord` and `arrow-string` suites passed 836 tests including doc tests. Focused Clippy passed. An [independent check](oracle.rs) computed expected outputs from the source vectors using Rust comparisons, explicit null handling and string predicates. It checked 90 arrays, 7,470 calls and 526,386 rows on each implementation. Coverage includes signed and unsigned keys with unused payloads in null slots, nullable dictionary values, nested slices, a nonzero scalar key, empty and all-null inputs, three string representations and both sides of the 256-byte cache boundary. Four more comparisons with a shared 16 KiB prefix matched 4,096 expected row results, including a scalar on either side of the dictionary. They exercise equality and ordering at the comparison threshold. The check used `rustc` directly with the same cached debug dependencies for both sides.

An [additional oracle](edge_oracle.rs) matched 20,800 more row results in 320 calls per version, including signed zeros, infinities, distinct NaN payloads, run-encoded dictionaries and null pattern keys. The combined total is 551,282 row checks per version.

The paired release run is still pending. The probe tests 8,192 distinct scattered keys at dictionary sizes 65,535 and 65,536 and lengths 256 and 257. This checks the cost of a cache with no hits across both boundaries. The original [40,000-entry, 8,192-key example](../../investigations/arrow-rs-hunt/results/parquet-e2e.md) falls below both thresholds.

## Owner decision

Measure around both thresholds and include repeated long keys, long shared prefixes and scattered keys. Unique long strings can grow the cache. Case-insensitive matching can still inspect dictionary-wide ASCII status. Avoid extrapolating the sparse case to the original workload.

## Replay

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
  cp "$CASE/oracle.rs" "$tree/arrow/examples/queue_21_oracle.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-test" cargo run --locked -p arrow --example queue_21_oracle)
  cp "$CASE/edge_oracle.rs" "$tree/arrow/examples/queue_21_edges.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-test" cargo run --locked -p arrow --example queue_21_edges)
  cp "$CASE/probe.rs" "$tree/arrow/examples/queue_21.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow --example queue_21)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_21" "$OUT/after-target/release/examples/queue_21" --cpu 3
```
