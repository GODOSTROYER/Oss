# Polars chunk compatibility

This local check compares the two private `DataFrameSerdeWrap` implementations at the same pinned Polars revision. The generator copies each checkout's wrapper and cursor into a separate module and redirects the wrapper's cursor import to that module. Both use the same Polars IPC code and serializer dependencies.

## Replay as a Cargo example

Use the unmodified checkout for `before` and a disposable checkout with the patch applied for `after`. Start in this directory. The generator creates a new file and refuses to overwrite an existing one.

```sh
before=/absolute/path/to/baseline
after=/absolute/path/to/patched
export RUSTUP_TOOLCHAIN=nightly-2026-12-16 POLARS_MAX_THREADS=2
python3 replay.py "$before" "$after" \
  --example "$after/crates/polars-plan/examples/check_25707.rs"
(cd "$after" && cargo run --locked -p polars-plan \
  --features serde,is_between --example check_25707)
```

## Replay using existing debug dependencies

The recorded run used this path on 64-bit Linux. Use a dedicated Cargo target with a single build of each dependency. The second command invokes rustc in a temporary directory and leaves both checkouts untouched.

```sh
export CARGO_TARGET_DIR=/absolute/path/to/polars-target
(cd "$after" && cargo test --locked -p polars-plan --features serde,is_between --lib)
python3 replay.py "$before" "$after" --prebuilt "$CARGO_TARGET_DIR/debug"
```

## What the checks cover

- Four frames at 11 chunk limits cover zero columns, zero rows, nullable integers with UTF-8 strings, and sorted data. The test compares complete MessagePack arrays, chunk headers and IPC bytes against independently assembled expectations. It checks legacy reads of new payloads, new reads of legacy payloads and new round trips, including schema and column flags. Wrapper JSON must match for equal chunk grouping.
- A separate 16 MiB integer column of `0xff` bytes crosses the new default once IPC metadata is included. It exercises both readers across different chunk groupings.
- Malformed layouts, invalid byte values and invalid chunk size overrides must return errors. Each override runs in a fresh process.
- The cursor test compares in-range seeks and reads against a contiguous buffer. On 64-bit systems, it also reads across a logical 4 GiB boundary by referencing one 16 MiB slice 256 times and adding a two-byte tail.

These checks cover the embedded frame. They do not establish compatibility across Polars release schema hashes, test a 4 GiB IPC allocation or measure Python pickle speed.
