# Arrow Rust · encode referenced spans of dense union children

**Ready for owner review** · Rank 20 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Draft for discussion

Dense union slices retain their original children. Converting many small slices to Arrow rows can therefore process the same child values over and over. This patch finds the minimum and maximum referenced offsets for each type ID, encodes just that interval and uses rebased offsets for both row lengths and row data. The bounds pass runs when the sum of retained child lengths is nonzero and at least twice the number of dense union rows. If each original row contributes one child row, that includes slices up to half the parent length. Unused child tails can make longer slices qualify. Sparse unions stay on the existing path. This avoids allocating rebased offsets where trimming saves little. A heavily skewed workload above half the parent length could miss a useful reduction. The bounds include any gaps and support repeated and out-of-order offsets.

One exception protects dictionaries. Shortening a key array can make the row converter gather values per key instead of encoding the dictionary once. For each referenced child containing a dictionary, including inside a nested field, the patch keeps the original child and its offsets. Other children can still shrink. Unused children pass through schema validation with zero rows.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The `arrow-row` package passed 139 tests including doc tests. Focused Clippy passed. Tests exercise unused child types, repeated and out-of-order offsets and the number of child rows actually encoded.

The [independent check](oracle.rs) passed on both versions. It compared a dictionary child with explicitly materialized strings, checked the following column and compared sliced row bytes against the whole encoding. Four inputs and 16 combinations of sort direction and null placement gave 896 slices with 277,696 sliced rows per version. Fixtures include a null key, a null dictionary entry, disordered offsets and narrow slices that would cross the gather threshold if trimmed. The bounds check selected 832 of the 896 slices. The two `arrow-row` libraries and the probes were compiled without optimization using `rustc` and the same cached release dependencies. The replay below uses Cargo.

A separate [row-by-row comparison](#independent-row-byte-comparison)
matched the two builds directly on all 13 non-dictionary workloads in the
release probe. All 851,966 row encodings across 502 slices were identical,
including 65,534 rows in the near-full case. The comparison covered
22,826,018 payload bytes. It was untimed. See `20-rows.log`.

### Dictionary regression and fix

The [original slice patch](https://github.com/GODOSTROYER/Oss/blob/6140cfa2e43db00f278b26739d3d483164df7b64/oss-engineering/review-queue/20-union/change.diff) shortened a child from 8,193 keys to 8,192. With 32,768 dictionary entries, that enabled gathering. Null keys could repeatedly copy a 4 KiB first entry that the output discarded. Valid repeated keys could also duplicate work.

The [initial check](diagnostic.rs) reproduced this. In the [expanded check](allocation-plus.rs), all 12 allocation counts matched the unpatched version. Only the 16-row short slice takes the bounds path under the new threshold. Each figure below counts requested bytes including positive reallocation growth during a single debug conversion.

| Input | Original | First patch | Revised |
|---|---:|---:|---:|
| All null keys, Utf8View | 842,966 | 35,213,106 | 842,966 |
| One null in eight, Utf8View | 857,302 | 4,928,306 | 857,302 |
| Repeated 4 KiB value, Utf8View | 9,519,160 | 13,585,937 | 9,519,160 |
| Repeated 4 KiB value, Utf8 | 9,519,160 | 17,681,701 | 9,519,160 |

The [nested and run-end check](ree.rs) matched whole and sliced row bytes within each version on 54,342 rows. Six of its 12 windows enter the bounds path. It includes repeated references to the last of 32,768 single-element runs. Keeping this dictionary intact avoids an extra linear run search per gathered key. This fixture covers run ends inside dictionaries. It does not test trimming plain run-end children. The checks archive records the source revision, the local snapshot commit and the hashes of the tested inputs.

### Suffixes that exercise the dictionary exception

The [supplemental check](half.py) generates a separate example from
[the allocation probe](allocation-plus.rs). Nine layouts use 32,768
dictionary entries and a parent with 16,385 keys. Each layout tests
suffixes of 8,192 and 16 rows. Both suffixes enter the bounds pass.
Shortening the keys would enable gathering. Keeping the dictionary
child intact avoids that switch.

The suffixes start at indices 8,193 and 16,369. Every eighth parent
event occurs at local indices 7, 15 and so on. Each repeated-value
fixture produced 4,353,024 encoded bytes in the longer suffix and 8,502
in the shorter one. The two implementations matched all 18 allocation
counts and output sizes. Within each build, every row matched its whole
encoding. The guard can still leave significant work for short slices.
See `20-half.log` for both runs.

### Release results

The [dictionary-only guard](https://github.com/GODOSTROYER/Oss/blob/bd8f57096dc1499b097ebd6c5c33de79b8d5c144/oss-engineering/review-queue/20-union/change.diff)
produced the same allocation totals as the initial slice patch on all 13
[release workloads](guarded-measurements.json). In particular, the
65,534-row slice still requested 5,244,922 bytes versus 4,982,552 in
the unpatched build. All six pairs were slower. This motivated the new
two-to-one threshold. The [new comparison](measurements.json) restores
the baseline allocation count for that slice. The other 12 allocation
pairs matched the previous guard. See the [initial measurements](initial-measurements.json)
and [earlier probe results](earlier-measurements.json) for context.

The [release probe](probe.rs) checks row bytes and decoded values
before timing one pass over all slices. It counts requested bytes,
including positive reallocation growth, in a separate pass. These
counts exclude frees and cannot establish peak memory. Across 13 cases,
seven requested fewer bytes and six requested the same amount. The
table shows the median of the six paired elapsed-time ratios.

| Workload | Requested bytes before → after | Time ratio | Faster pairs |
|---|---:|---:|---:|
| Dense, two slices | 7,278,292 → 5,116,156 | 0.393 | 5/6 |
| Dense, 32 slices | 76,148,032 → 5,305,096 | 0.086 | 6/6 |
| Dense, 128 slices | 296,531,200 → 5,522,632 | 0.024 | 6/6 |
| Random nullable, 32 slices | 103,015,946 → 6,906,398 | 0.073 | 6/6 |
| Repeated offsets, 128 slices | 296,531,200 → 4,377,856 | 0.018 | 6/6 |
| Full span, eight slices | 21,052,240 → 21,052,240 | 1.034 | 2/6 |
| Nearly full, one slice | 4,982,552 → 4,982,552 | 0.989 | 4/6 |

The largest reductions came from repeatedly encoding small windows
of the same children. Full-span offsets provide little opportunity
to shrink. Treat times on controls cautiously. The whole dense case
had one paired ratio above ten on this shared machine.

All 12 [dictionary checks](allocation-measurements.json) reported equal
requested bytes and equal output sizes across the six release pairs.
The [base](20-ree-base.log) and [patched](20-ree-after.log) nested and
run-end probes also agreed on 623,277 output bytes. See `20b-paired.log`
in the checks archive for all 13 cases and the historical comparison.

## Owner decision

Review the cutoff on uneven children and slices covering more than half
of a parent. [Draft PR #12235](https://github.com/apache/arrow-rs/pull/12235)
also changes the union encoder. It reuses null information and optimizes
row lengths, while this change reduces the child ranges converted. If
combining them, take nulls and row bytes from the same child slice so
rebased offsets index both correctly. For example, selecting the middle
two rows of `[null, 10, 20, 30]` must preserve both valid values after
rebasing. Coordinate first and repeat the tests and measurements on the
combined implementation.

## Replay

Use the [checkout instructions](../README.md#replay) first. Use [the shared Arrow prerequisites](../HANDOFF.md#arrow-rust-replays). The probe is a local Cargo example and stays outside the patch.

```bash
set -euo pipefail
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
  python3 -B "$CASE/half.py" prepare > "$tree/arrow-row/examples/queue_20_half.rs"
  cp "$CASE/allocation-plus.rs" "$tree/arrow-row/examples/queue_20_allocation.rs"
  cp "$CASE/ree.rs" "$tree/arrow-row/examples/queue_20_ree.rs"
  cp "$CASE/probe.rs" "$tree/arrow-row/examples/queue_20.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-row --example queue_20 --example queue_20_allocation --example queue_20_ree --example queue_20_half)
  "$OUT/$side-target/release/examples/queue_20_half" > "$OUT/$side-half.txt"
  "$OUT/$side-target/release/examples/queue_20_ree" > "$OUT/20-ree-$side.log"
done
python3 -B "$CASE/half.py" compare "$OUT/base-half.txt" "$OUT/after-half.txt"
python3 "$CASE/../paired.py" "$OUT/allocation-measurements.json" "$OUT/base-target/release/examples/queue_20_allocation" "$OUT/after-target/release/examples/queue_20_allocation" --cpu 3
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_20" "$OUT/after-target/release/examples/queue_20" --cpu 3
python3 -B "$CASE/check20.py" "$OUT/measurements.json" \
  --allocation-json "$OUT/allocation-measurements.json" \
  --ree "$OUT/20-ree-base.log" "$OUT/20-ree-after.log"
```

To check the archived run against the previous guard on the original
target, run [the checker](check20.py) with the released files and
`--previous`. A fresh build on a different target can have different
allocation totals.

```bash
python3 -B "$CASE/check20.py" "$CASE/measurements.json" \
  --previous "$CASE/guarded-measurements.json" \
  --allocation-json "$CASE/allocation-measurements.json" \
  --ree "$CASE/20-ree-base.log" "$CASE/20-ree-after.log"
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
