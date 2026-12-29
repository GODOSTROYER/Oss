# Arrow Rust · encode referenced spans of dense union children

**Checkpoint · dictionary guard tested, release comparison pending** · Rank 20 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip) · [Earlier paired measurements](measurements.json)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Draft for discussion

Dense union slices retain their original children. Converting many small slices to Arrow rows can therefore process the same child values over and over. This patch finds the minimum and maximum referenced offsets for each type ID, encodes just that interval and uses rebased offsets for both row lengths and row data. It only takes this path when the total length of the children exceeds the dense union length. Sparse and compact unions use the existing code. The bounds include any gaps and support repeated and out-of-order offsets.

One exception protects dictionaries. Shortening a key array can make the row converter gather values per key instead of encoding the dictionary once. For a nonempty child containing a dictionary, including inside a nested field, the patch keeps the original child and its offsets. Other children can still shrink. Unused children pass through schema validation with zero rows.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The `arrow-row` package passed 139 tests including doc tests. Focused Clippy passed. Tests exercise unused child types, repeated and out-of-order offsets and the number of child rows actually encoded.

The [independent check](oracle.rs) passed on both versions. It compared a dictionary child with explicitly materialized strings, checked the following column and compared sliced row bytes against the whole encoding. Four inputs and 16 combinations of sort direction and null placement gave 896 slices with 277,696 sliced rows per version. Fixtures include a null key, a null dictionary entry, disordered offsets and narrow slices that would cross the gather threshold if trimmed. This check used `rustc` directly with the same cached debug dependencies for both sides. The replay below also provides a Cargo command.

A separate [row-by-row comparison](#independent-row-byte-comparison)
matched the two builds directly on all 13 non-dictionary workloads in the
release probe. All 851,966 row encodings across 502 slices were identical,
including 65,534 rows in the near-full case. The comparison covered
22,826,018 payload bytes. It was untimed. See `20-rows.log`.

### Dictionary regression and fix

The [original slice patch](https://github.com/GODOSTROYER/Oss/blob/6140cfa2e43db00f278b26739d3d483164df7b64/oss-engineering/review-queue/20-union/change.diff) shortened a child from 8,193 keys to 8,192. With 32,768 dictionary entries, that enabled gathering. Null keys could repeatedly copy a 4 KiB first entry that the output discarded. Valid repeated keys could also duplicate work.

The [initial check](diagnostic.rs) reproduced this. The [expanded allocation check](allocation-plus.rs) now matches the unpatched result on all 12 cases. Each figure counts requested bytes including positive reallocation growth during a single debug conversion.

| Input | Original | First patch | Revised |
|---|---:|---:|---:|
| All null keys, Utf8View | 842,966 | 35,213,106 | 842,966 |
| One null in eight, Utf8View | 857,302 | 4,928,306 | 857,302 |
| Repeated 4 KiB value, Utf8View | 9,519,160 | 13,585,937 | 9,519,160 |
| Repeated 4 KiB value, Utf8 | 9,519,160 | 17,681,701 | 9,519,160 |

The [nested and run-end check](ree.rs) matched whole and sliced row bytes on 54,342 rows per version. It includes repeated references to the last of 32,768 single-element runs. Keeping this child intact avoids an extra linear run search per gathered key. The checks archive records the source revision, the local snapshot commit and the hashes of the tested inputs.

### Earlier release results

The revised release comparison is pending. For the first patch, the [release probe](probe.rs) checked sliced row bytes against a whole conversion and checked the decoded values. Six more paired runs on 65,536 rows reproduced the allocation trade-off observed [earlier](earlier-measurements.json). Each entry below is the cumulative number of bytes requested in one pass, counting positive reallocation growth. It excludes deallocations and does not measure peak memory.

| Workload | Original bytes | Patched bytes |
|---|---:|---:|
| Dense, 128 slices | 296,531,200 | 5,522,632 |
| Repeated offsets, 128 slices | 296,531,200 | 4,377,856 |
| Random nullable, 32 slices | 103,015,946 | 6,906,398 |
| Sparse, 128 slices | 7,517,440 | 7,517,440 |
| Full span, eight slices | 21,052,240 | 21,052,240 |
| Near-full slice | 4,982,552 | 5,244,922 |

Each of the six paired runs was faster on the first three workloads. The near-full case used 5.3% more allocation. Timing varied too much on the shared host to quantify small changes or claim a downstream speedup.

## Owner decision

Rerun the paired measurements with the dictionary guard.

Weigh the bounds pass and rebase buffer against the savings when callers partition large dense unions. Consider the near-full cost in particular. [PR #12235](https://github.com/apache/arrow-rs/pull/12235) also changes union row encoding, focusing on null handling and length calculation. Coordinate before proposing this change and rerun the benchmarks together if those changes land.

## Replay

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
  cp "$CASE/oracle.rs" "$tree/arrow-row/examples/queue_20_oracle.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-test" cargo run --locked -p arrow-row --example queue_20_oracle)
  cp "$CASE/diagnostic.rs" "$tree/arrow-row/examples/queue_20_dictionary.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-test" cargo run --locked -p arrow-row --example queue_20_dictionary)
  for name in allocation-plus ree; do
    target="queue_20_${name//-/_}"
    cp "$CASE/$name.rs" "$tree/arrow-row/examples/$target.rs"
    (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-test" cargo run --locked -p arrow-row --example "$target")
  done
  cp "$CASE/probe.rs" "$tree/arrow-row/examples/queue_20.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-row --example queue_20)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_20" "$OUT/after-target/release/examples/queue_20" --cpu 3
```

### Independent row-byte comparison

The [comparison script](rows.py) prepares a disposable copy of the release probe for each checkout. It keeps the input generator, slice traversal, whole-row assertions and decoded-value checks. It replaces the timing loop with a stream of the rows from the checked slices. The script compares every row directly and reports one SHA-256 digest per workload. Each digest includes an unsigned 64-bit little-endian length followed by the row bytes for every row in order. It excludes the workload header.

Run this after the regular example builds with the same locked dependencies, worktrees and target directories. Keep the original benchmark untouched.

```bash
(
  set -euo pipefail
  for side in base after; do
    tree="$OUT/$side"
    python3 -B "$CASE/rows.py" prepare "$CASE/probe.rs" > "$tree/arrow-row/examples/queue_20_rows.rs"
    (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-row --example queue_20_rows)
    "$OUT/$side-target/release/examples/queue_20_rows" > "$OUT/$side-rows.bin"
  done
  python3 -B "$CASE/rows.py" compare "$OUT/base-rows.bin" "$OUT/after-rows.bin"
)
```

The recorded control used direct rustc builds of the two row libraries and examples with shared cached dependencies. The Cargo replay above uses the existing release targets. Compare both sides within the same run. The seeded random fixture depends on the locked rand version and platform. These digests apply to the measured non-dictionary cases only.
