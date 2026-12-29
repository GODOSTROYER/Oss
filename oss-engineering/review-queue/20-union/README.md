# Arrow Rust · encode referenced spans of dense union children

**Checkpoint · dictionary allocation regression** · Rank 20 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip) · [Paired measurements](measurements.json)

**Base** · [39b2dd79476c45c1500820fcf873ecce716c9dcd](https://github.com/apache/arrow-rs/tree/39b2dd79476c45c1500820fcf873ecce716c9dcd)

## Draft for discussion

Dense union slices retain their original children. Converting many small slices to Arrow rows can therefore process the same child values over and over. This patch finds the minimum and maximum referenced offsets for each type ID, encodes just that interval and uses rebased offsets for both row lengths and row data. It only takes this path when the total length of the children exceeds the dense union length. Sparse and compact unions use the existing code. The bounds include any gaps and support repeated and out-of-order offsets.

AI assistance was used for the implementation, tests, measurements and draft.

## Verified locally

The `arrow-row` package passed 138 tests including doc tests. Focused Clippy passed. Tests exercise unused child types, repeated and out-of-order offsets and the number of child rows actually encoded.

The [independent check](oracle.rs) passed on both versions. It compared a dictionary child with explicitly materialized strings, checked the following column and compared sliced row bytes against the whole encoding. Four inputs and 16 combinations of sort direction and null placement gave 896 slices with 277,696 sliced rows per version. Fixtures include a null key, a null dictionary entry, disordered offsets and narrow slices that cross a dictionary conversion threshold. This check used `rustc` directly with the same cached debug dependencies for both sides. The replay below also provides a Cargo command.

The [release probe](probe.rs) checked sliced row bytes against a whole conversion and checked the decoded values. Six more paired runs on 65,536 rows reproduced the allocation trade-off observed [earlier](earlier-measurements.json). Each entry below is the cumulative number of bytes requested in one pass, counting positive reallocation growth. It excludes deallocations and does not measure peak memory.

| Workload | Original bytes | Patched bytes |
|---|---:|---:|
| Dense, 128 slices | 296,531,200 | 5,522,632 |
| Repeated offsets, 128 slices | 296,531,200 | 4,377,856 |
| Random nullable, 32 slices | 103,015,946 | 6,906,398 |
| Sparse, 128 slices | 7,517,440 | 7,517,440 |
| Full span, eight slices | 21,052,240 | 21,052,240 |
| Near-full slice | 4,982,552 | 5,244,922 |

Each of the six paired runs was faster on the first three workloads. The near-full case used 5.3% more allocation. Timing varied too much on the shared host to quantify small changes or claim a downstream speedup.

The [dictionary check](diagnostic.rs) found a blocker in this revision.
With 32,768 Utf8View entries, slicing 8,193 keys to 8,192 switches the
dictionary encoder to gathering. A null key then gathers the first entry
even though its data is discarded. Using a 4 KiB first entry and all-null
keys raised requests from 842,966 to 35,213,106 bytes for the same 8,192
bytes of output. With every eighth key null, requests rose from 857,302
to 4,928,306 bytes. All eight debug cases matched the whole row bytes.
The log lists the case, bytes requested and output bytes.

## Owner decision

Resolve the dictionary regression first and rerun the package, oracle and benchmarks. Weigh the bounds pass and rebase buffer against the savings when callers partition large dense unions. Consider the near-full cost in particular. [PR #12235](https://github.com/apache/arrow-rs/pull/12235) also changes union row encoding, focusing on null handling and length calculation. Coordinate before proposing this change and rerun the benchmarks together if those changes land.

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
  cp "$CASE/probe.rs" "$tree/arrow-row/examples/queue_20.rs"
  (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p arrow-row --example queue_20)
done
python3 "$CASE/../paired.py" "$OUT/measurements.json" "$OUT/base-target/release/examples/queue_20" "$OUT/after-target/release/examples/queue_20" --cpu 3
```
