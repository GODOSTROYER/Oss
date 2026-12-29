# Arrow Rust · limit dictionary work for scalar predicates

**Checkpoint · release comparison pending** · Rank 21 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Draft for discussion

A short slice can retain a large dictionary. Scalar predicates can spend more time computing a result for every dictionary entry than for the few referenced by the slice.

Consider the following two paths for dictionaries with at least 1,024 entries.

- **Scalar comparisons** normalize the requested keys when there are at least
  `usize::BITS` dictionary entries per key. On this host that requires
  64 entries per key. Run-end expansion stays on its existing path. Skip
  masked keys and null values. For variable-width byte scalars longer than
  256 bytes, keep the two most recently computed comparison results to
  limit repeated prefix scans. A hit does not change their order.
- **Scalar string predicates** traverse the original keys when there are
  at least eight entries per key. Cache results for ordered and regex
  patterns and for values over 256 bytes. Two bits per dictionary entry
  track whether a result is present and whether it matched. Allocate them
  on first use if the payload fits in one machine word per requested key.
  Otherwise use a hash map of the referenced keys. Allocator rounding can
  exceed the bit budget. A case-insensitive match can still examine the
  dictionary to check whether all values are ASCII.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The `arrow-ord` and `arrow-string` suites passed 838 tests including doc tests. Focused Clippy passed. An [independent check](oracle.rs) computed expected outputs from the source vectors using Rust comparisons, explicit null handling and string predicates. It checked 90 arrays, 7,470 calls and 526,386 rows on each implementation. Coverage includes signed and unsigned keys with unused payloads in null slots, nullable dictionary values, nested slices, a nonzero scalar key, empty and all-null inputs, three string representations and both sides of the 256-byte cache boundary. Four more comparisons with a shared 16 KiB prefix matched 4,096 expected row results, including a scalar on either side of the dictionary. They exercise equality and ordering at the comparison threshold. The check used `rustc` directly with the same cached debug dependencies for both sides.

An [additional oracle](edge_oracle.rs) matched 20,800 more row results in 320 calls per version, including signed zeros, infinities, distinct NaN payloads, run-encoded dictionaries and null pattern keys. The combined total is 551,282 row checks per version.

[Masked-key and repetition checks](sentinel.rs) add all-null keys, null
dictionary values, an out-of-range unsigned payload under a null, and
ordered patterns on either side of the width and size thresholds. The output
bits hidden by a null can differ. The logical results, including `DISTINCT`,
matched. The debug times in `21-sentinel.log` are diagnostic only.
[Dependency fingerprints](deps.sha256) record the 29 shared dependencies used
to build [the tested modules](subject.rs). The Cargo commands below use the
full packages.

### How many searches run?

[An instrumented copy](order_count.py) counts the ordered predicate and
its substring searches on 1,024 rows with two alternating 256-byte values,
null keys and a null dictionary value. All cases returned 256 true,
256 false and 512 null results. The counters are outside the timed probes.
See [the fixture](ordered.rs) and `21-ordered.log`.

| Dictionary entries | Evaluations before → after | Searches before → after | Cache lookups after |
|---:|---:|---:|---|
| 8,191 | 8,191 → 8,191 | 8,253 → 8,253 | None |
| 8,192 | 8,192 → 2 | 8,254 → 64 | 512 in the bitmap |
| 32,768 | 32,768 → 2 | 32,830 → 64 | 512 in the bitmap |
| 32,769 | 32,769 → 2 | 32,831 → 64 | 512 in the map |

The last two rows straddle the bitmap cutoff on a 64-bit host. The
fixture derives that boundary from the target word size. The direct Rust
build used the same checked dependencies as the row comparisons.

### Release results

The [73-workload probe](probe.rs) and the [24 pattern cases](patterns.rs)
are awaiting paired release results. The pattern cases vary one, two and
1,024 distinct keys, two pattern kinds, two byte widths and two dictionary
sizes. The [Python check](pattern_oracle.py) models segment matching
independently and checks every output label. Each `-us` number is the
mean elapsed time for a pass over all slices in that workload. Each
`-bytes` number counts requested allocation bytes and positive reallocation
growth for a separate verification pass. It does not measure peak or
retained memory.

For `repeat-ordered-l256` and `repeat-ordered-l257`, both widths use a full
scan at 8,191 entries and a packed cache at 8,192. The hash cache comment
in the benchmark source describes an earlier implementation.

The probe tests 8,192 distinct scattered keys at dictionary sizes 65,535 and 65,536 and lengths 256 and 257. This checks the cost of a cache with no hits across both boundaries. The original [40,000-entry, 8,192-key example](../../investigations/arrow-rs-hunt/results/parquet-e2e.md) falls below both thresholds.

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
  cp "$CASE/sentinel.rs" "$tree/arrow/examples/queue_21_sentinel.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-test" cargo run --locked -p arrow --example queue_21_sentinel)
  cp "$CASE/patterns.rs" "$tree/arrow/examples/queue_21_patterns.rs"
  cp "$CASE/probe.rs" "$tree/arrow/examples/queue_21.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow --example queue_21 --example queue_21_patterns)
  "$OUT/$side-target/release/examples/queue_21_patterns" > "$OUT/patterns-$side.log"
done
python3 -B "$CASE/order_count.py" "$OUT"
python3 -B "$CASE/pattern_oracle.py" "$OUT/patterns-base.log" "$OUT/patterns-after.log"
python3 "$CASE/../paired.py" "$OUT/pattern-measurements.json" "$OUT/base-target/release/examples/queue_21_patterns" "$OUT/after-target/release/examples/queue_21_patterns" --cpu 3
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_21" "$OUT/after-target/release/examples/queue_21" --cpu 3
```
