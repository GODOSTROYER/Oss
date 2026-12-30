# Polars · Read LazyFrame IPC chunks across writer formats

**Ready for owner feedback on PR 31832** · Rank 4 · [All contributions](../HANDOFF.md) · [Test patch](review-31832/chunks.diff)

**Original base** · [b520bc63e5d199b9944e0d9465483e35805faed5](https://github.com/pola-rs/polars/tree/b520bc63e5d199b9944e0d9465483e35805faed5)

The [current comparison](review-31832/) uses the exact parent and head of
[PR 31832](https://github.com/pola-rs/polars/pull/31832). All 63 plan
reads matched across the parent, the PR and the local comparison. The
test builds legacy and binary chunks directly and checks both decoder paths.
On [the selected main revision](review-31832/#check-on-the-selected-main-revision),
64 library tests passed and one was ignored. Both serialization tests also
passed with writer limits of 1, 19 and 256 bytes.
Human review and authorship rules apply to any upstream communication.

The [original implementation](change.diff) and [checks](checks.zip) below
remain available for comparison at their original schema fingerprint.

## Local comparison

For [Polars #25707](https://github.com/pola-rs/polars/issues/25707), the saved experiment replaces integer-by-integer MessagePack encoding of embedded IPC data with binary chunks. It uses a default chunk size of 16 MiB, keeps a reader for the earlier integer sequences and checks the chunk layout. The intent is to avoid per-byte work and high-bit expansion. The serialization input is an in-memory `DslPlan::DataFrameScan`. Deserialization starts from the serialized plan. The timings include the surrounding plan machinery.

Codex assisted with the implementation, tests, measurements and these local notes.

## Verified locally

The `polars-plan` library passed 66 tests with one ignored. All 43 `polars-utils` tests passed. Four cases passed at each chunk override of 1, 19 and 256 bytes.

The [wrapper comparison](compat/README.md) checked four frames at eleven limits, a payload crossing the default limit, malformed chunks, invalid overrides and cursor positioning across a logical 4 GiB boundary. Both extracted wrappers use the same IPC and serializer dependencies. This does not test a 4 GiB allocation or exchange between different Polars releases.

### Exchange and independent reads

The [plan comparison](cross.py) exercised seven plans with both writers
and both readers. All 28 reads passed at the pinned DSL 24.0 schema hash.
Each reader rejected seven malformed plans at the format layer. The
probe rejected two more inputs for trailing bytes or incorrect data.
The [independent IPC check](inspect_wire.py) reconstructed the payload
from each representation and checked 2,958,755 rows with PyArrow. The
sorted three-row column preserved its flag. The 20 MB case split one
floating-point buffer across two chunks at 16 MiB. These checks cover
this specific scan plan and schema version.

### Release measurements

All five nonempty timed fixtures serialized and deserialized faster in
every one of the [12 process pairs](measurements.json). The sorted plan
appears only in the exchange. Time ratios are medians of paired
after/before times. Each process warms up, then times serialization and
deserialization within its own build. File exchange, verification and
cleanup are outside the timer. The largest case has only one timed
iteration per process. More builds ran on this host at the same time.
Treat the ratios as local observations.

| Input | Original plan bytes | Revised plan bytes | Encode ratio | Decode ratio |
|---|---:|---:|---:|---:|
| Empty | 622 | 581 | 0.523 | 0.687 |
| 1 MiB of byte 127 | 1,049,217 | 1,049,175 | 0.028 | 0.095 |
| 1 MiB of byte 128 | 2,097,793 | 1,049,175 | 0.043 | 0.053 |
| 131,072 floating-point values | 1,571,956 | 1,049,169 | 0.018 | 0.041 |
| 65,536 mixed rows | 2,441,372 | 2,106,197 | 0.043 | 0.075 |
| 2,500,000 floating-point values | 29,980,364 | 20,002,134 | 0.054 | 0.053 |

Byte 128 crosses the positive fixint boundary. The original wire format
added exactly 1 MiB for that change. Both patched plans were the same
size. Empty plans had more variable results. They decoded more slowly
in four pairs. See `04-verified-plans.log` for exchange records and
`04-pairs.log` for executable hashes in the checks archive.

## Owner decision

[PR 31832](https://github.com/pola-rs/polars/pull/31832) by sajalsuhane overlaps this work. Keep this as a comparison. The [project policy](https://github.com/pola-rs/polars/blob/b520bc63e5d199b9944e0d9465483e35805faed5/AI_POLICY.md) reserves upstream interactions and submission text for humans. Any future code contribution needs an accepted issue, human verification and disclosure of tools and scope. Keep these generated notes in this portfolio. Coordinate with the author and maintainers before considering a contribution.

## Replay

Use the [checkout instructions](../README.md#replay) and [wrapper replay](compat/README.md). The commands below use separate targets. The local release build shares a target, touches the changed sources before each build and copies out each binary. Select an available CPU if 3 is unavailable.

The independent check used PyArrow 27.0.0, NumPy 2.5.5 and msgpack
1.2.4. Install them in a disposable Python environment or omit both
`--check-ipc` and `--require-ipc` for native plan checks alone. The
[record checker](check_plans.py) also works offline with the archived
measurements and `04-verified-plans.log` extracted from the checks.

```bash
(
  set -euo pipefail
  export RUSTUP_TOOLCHAIN=nightly-2026-12-16 POLARS_MAX_THREADS=1
  unset POLARS_SERIALIZE_LAZYFRAME_MAX_BYTE_SLICE_LEN POLARS_SKIP_DSL_HASH_VERIFICATION
  (cd "$AFTER" && cargo test --locked -p polars-plan --features serde,is_between --lib && cargo test --locked -p polars-utils --lib)
  (
    cd "$AFTER"
    for limit in 1 19 256; do
      POLARS_SERIALIZE_LAZYFRAME_MAX_BYTE_SLICE_LEN=$limit \
        cargo test --locked -p polars-plan --features serde,is_between --lib serializable_plan::tests
    done
  )
  export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_LTO=false
  export CARGO_PROFILE_RELEASE_CODEGEN_UNITS=64 CARGO_PROFILE_RELEASE_DEBUG=0
  for side in base after; do
    tree="$OUT/$side"
    mkdir -p "$tree/crates/polars-plan/examples"
    cp "$CASE/probe.rs" "$tree/crates/polars-plan/examples/review_wire.rs"
    (cd "$tree" && CARGO_TARGET_DIR="$OUT/$side-target" cargo build --locked --release -p polars-plan --features serde,is_between --example review_wire)
  done
  base="$OUT/base-target/release/examples/review_wire"
  after="$OUT/after-target/release/examples/review_wire"
  python3 -B "$CASE/cross.py" --check-ipc "$base" "$after" | tee "$OUT/04-verified-plans.log"
  python3 "$CASE/../paired.py" "$OUT/measurements.json" "$base" "$after" --cpu 3 --rounds 12
  python3 -B "$CASE/check_plans.py" "$OUT/measurements.json" "$OUT/04-verified-plans.log" --require-ipc
)
```
