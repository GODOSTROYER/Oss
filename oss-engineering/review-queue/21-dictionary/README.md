# Arrow Rust · limit dictionary work for scalar predicates

**Ready for owner review** · Rank 21 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Draft for discussion

A short slice can retain a large dictionary. Scalar predicates can spend more time computing a result for every dictionary entry than for the few referenced by the slice.

Both paths require a dictionary with at least 1,024 entries.

- **Scalar comparisons** compare only the requested keys when there are at
  least `usize::BITS` dictionary entries per key (64 on this host).
  Run-end expansion stays on the original path. Skip masked keys and null
  values. For byte scalars over 256 bytes, keep the eight most recently
  computed results to limit repeated prefix scans.
- **Scalar string predicates** use the original keys when there are at
  least eight entries per key. Cache ordered and regex results, even for
  short strings. For other predicates, cache only on values longer than
  256 bytes when the pattern is also that long or uses substring search.
  Case-insensitive matching can still scan the dictionary for ASCII text.

The string cache uses two bits per entry (seen, result) when those bits
fit in one machine word per requested row. It allocates on first use.
Allocator rounding can increase that size. Sparser inputs use the same
eight-entry limit as comparisons. Both fixed caches evict in insertion
order. A hit leaves the order unchanged. This bounds memory on slices
where every key is distinct.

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

The [instrumented copy](order_count.py) and [fixture](ordered.rs) count
ordered LIKE evaluations and substring searches outside the timed probe.
Each of 12 fixtures has 1,024 rows. The two-key fixture includes nulls.
It returned 256 true, 256 false and 512 null values. The others cycle
through eight or nine valid keys. [A separate model](check_counts.py)
checked every counter for both versions. The full Cargo replay
reproduced the 24 counter records byte for byte, including 12,288
checked rows per side. See `21-ordered.log` and `21f-ordered-cargo.log`
in the checks archive.

| Entries | Keys | Evaluations before → after | Searches before → after | Cache hits |
|---:|---:|---:|---:|---|
| 8,191 | 2 | 8,191 → 8,191 | 8,253 → 8,253 | No cache |
| 8,192 | 2 | 8,192 → 2 | 8,254 → 64 | 510 bitmap |
| 8,192 | 9 | 8,192 → 9 | 8,471 → 288 | 1,015 bitmap |
| 32,768 | 9 | 32,768 → 9 | 33,047 → 288 | 1,015 bitmap |
| 32,769 | 8 | 32,769 → 8 | 33,017 → 256 | 1,016 fixed |
| 32,769 | 9 | 32,769 → 1,024 | 33,048 → 32,768 | 0 fixed |

The last two dictionary sizes straddle the bitmap cutoff on a 64-bit
host. A cycle of nine distinct values can miss on every fixed-cache
lookup. In this fixture that almost eliminates the search savings.
Longer patterns can cost more than a dictionary scan. The boundary
depends on the target word size.

### Distinct keys

[All 48 allocation checks](sparse/) passed. They compare Utf8 and
Utf8View, 256- and 257-byte values, four predicates and three dictionary
sizes. None of the 1,024 keys repeat. Requested bytes fell on 40 fixtures
and rose by 5,328 on eight. The increases were ordered and regex cases
at 32,768 entries. Short equality and prefix predicates requested 1,576
bytes on every revised fixture. This probe used isolated optimized
Rust modules. [Raw counts](sparse/results.csv) include positive
reallocation growth and exclude setup and assertions.

### Release results

The [77-workload probe](probe.rs) and [24 pattern cases](patterns.rs)
each ran twice in six alternating pairs on one CPU. Each `-us` value
is the mean time for a pass over all slices. Each `-bytes` value counts
requested bytes and positive reallocation growth in a separate
verification pass. It does not measure peak memory. All 4,848 observations
are retained. Group throttling occurred during 17 of 24 main processes
and eight of 24 pattern processes. The paired ratios below are medians
across all 12 pairs, including outliers.

In the [main comparison](measurements.json), median times fell on 65 of
77 workloads. Only 42 improved in all 12 pairs. Requested bytes fell
on 35, rose on 15 and stayed unchanged on 27. Based on the source
thresholds, 50 workloads qualify. Of those, 47 had lower median times
and 40 were faster in every pair. The table includes controls. The 40,000-entry batch, for example, uses the existing path
on both builds. All six distinct-key probes at 65,535 entries had
higher median times despite staying below the cutoff. This variability
limits the conclusions we can draw from small changes.

| Workload | Patched / original time | Faster pairs | Requested bytes before → after |
|---|---:|---:|---:|
| 8,192 rows, 40,000 values, LIKE | 0.971 | 7/12 | 7,392 → 7,392 |
| 8,192 rows, 524,288 values, equality | 0.139 | 12/12 | 66,776 → 66,616 |
| 8,192 rows, 524,288 values, LIKE | 0.072 | 12/12 | 67,928 → 12,584 |
| Eight cycling keys, LIKE | 0.013 | 12/12 | 9,688 → 2,728 |
| Nine cycling keys, LIKE | 0.409 | 11/12 | 9,688 → 2,728 |
| Eight cycling keys, less than | 0.026 | 12/12 | 8,536 → 8,376 |
| Nine cycling keys, less than | 1.004 | 6/12 | 8,536 → 8,376 |
| Null key hiding an invalid index | 0.041 | 12/12 | 8,536 → 8,376 |
| Distinct 256-byte values, LIKE `'x'` | 1.460 | 2/12 | 9,432 → 11,432 |
| Distinct 257-byte values, LIKE `'x'` | 1.271 | 1/12 | 9,432 → 11,432 |

The cycling and null-key rows use 1,024 keys. The final two rows use
8,192 distinct keys. All seven use 65,536 dictionary entries.
The less-than comparison with nine cycling keys was slower in the first
set and slightly faster in the second. The distinct-key LIKE equality
checks were slower in both sets.
In the [pattern comparison](pattern-measurements.json), 19 of 24
medians were lower, three in every pair. Nine of 12 at 8,192
entries had lower medians. All 12 requested 2,256 more bytes. At that size, single-key and
alternating ordered patterns took about one eighth as long, while
distinct-key regex medians rose 21% and 16% at 256 and 257 bytes.
The [pattern model](pattern_oracle.py) checked 24,576 rows separately.

The [previous revision](https://github.com/GODOSTROYER/Oss/tree/4e62729bc7f4a4146d9209d213d682e7eb332a4e/oss-engineering/review-queue/21-dictionary)
used a hash map for very sparse string inputs. Its
[73 workloads](previous-measurements.json) and
[24 pattern cases](previous-pattern-measurements.json) are retained
for comparison. With 8,192 rows and 524,288 entries, the LIKE probe
requested 569,780 bytes against 67,928 on the reference. The revised
patch replaces that map with bounded storage.

## Owner decision

Weigh scan savings against the extra bitmap and the eight-result limit.
The [original 40,000-entry, 8,192-key workload](../../investigations/arrow-rs-hunt/results/parquet-e2e.md)
falls below both ratio thresholds. Do not extrapolate the sparse results
to that case.

## Replay

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
set -euo pipefail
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
python3 -B "$CASE/order_count.py" "$OUT" > "$OUT/order-counts.log"
python3 -B "$CASE/check_counts.py" "$OUT/order-counts.log"
bash "$CASE/sparse/replay.sh" "$BASE" "$AFTER" "$OUT/sparse"
python3 -B "$CASE/pattern_oracle.py" "$OUT/patterns-base.log" "$OUT/patterns-after.log"
python3 "$CASE/../paired.py" "$OUT/pattern-measurements.json" "$OUT/base-target/release/examples/queue_21_patterns" "$OUT/after-target/release/examples/queue_21_patterns" --cpu 3 --rounds 12
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_21" "$OUT/after-target/release/examples/queue_21" --cpu 3 --rounds 12
```
