# Polars · serialize LazyFrame bytes in bulk

**Comparison only · release checks pending** · Rank 4 · [All contributions](../HANDOFF.md) · [Patch](change.diff) · [Checks](checks.zip)

**Base** · [b520bc63e5d199b9944e0d9465483e35805faed5](https://github.com/pola-rs/polars/tree/b520bc63e5d199b9944e0d9465483e35805faed5)

## Local comparison

For [Polars #25707](https://github.com/pola-rs/polars/issues/25707), the saved experiment replaces integer-by-integer MessagePack encoding of embedded IPC data with binary chunks. It uses a default chunk size of 16 MiB, keeps a reader for the earlier integer sequences and checks the chunk layout. The intent is to avoid per-byte work and high-bit expansion. The serialization input is an in-memory `DslPlan::DataFrameScan`. Deserialization starts from the serialized plan. The timings include the surrounding plan machinery.

Codex assisted with the implementation, tests, measurements and these local notes.

## Verified locally

The `polars-plan` library passed 66 tests with one ignored. All 43 `polars-utils` tests passed. Four cases passed at each chunk override of 1, 19 and 256 bytes.

The [wrapper comparison](compat/README.md) checked four frames at eleven limits, a payload crossing the default limit, malformed chunks, invalid overrides and cursor positioning across a logical 4 GiB boundary. Both extracted wrappers use the same IPC and serializer dependencies. This does not test a 4 GiB allocation or exchange between different Polars releases.

The separate [plan comparison](cross.py) and six paired release samples are pending. The former exchanges seven fixtures in both directions at the pinned DSL schema version. The latter times serialization and deserialization within each build, separately from file exchange, verification and cleanup. Each process times just one 20 MB sample after warmup.

## Owner decision

[PR 31832](https://github.com/pola-rs/polars/pull/31832) by sajalsuhane overlaps this work. Keep this as a comparison. The [project policy](https://github.com/pola-rs/polars/blob/b520bc63e5d199b9944e0d9465483e35805faed5/AI_POLICY.md) reserves upstream interactions and submission text for humans. Any future code contribution needs an accepted issue, human verification and disclosure of tools and scope. Keep these generated notes in this portfolio. Coordinate with the author and maintainers before considering a contribution.

## Replay

Use the [checkout instructions](../README.md#replay) and [wrapper replay](compat/README.md). The commands below use separate targets. The local release build shares a target, touches the changed sources before each build and copies out each binary. Select an available CPU if 3 is unavailable.

```bash
(
  set -e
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
  python3 -B "$CASE/cross.py" "$base" "$after"
  python3 "$CASE/../paired.py" "$OUT/measurements.json" "$base" "$after" --cpu 3
)
```
