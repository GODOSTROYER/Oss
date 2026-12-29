# Arrow Rust checks on 32-bit WebAssembly

## Extracted code

This check uses Rust 1.101.0 with the `wasm32-wasip1` standard library, Node.js 24.22.3, Python 3, Git and the locally cached `num-traits` 0.2.19 source. No Cargo build or download is needed. The WebAssembly program requires a four-byte `usize` at run time.

Set `BASE` to a clean Arrow Rust tree at `39b2dd79476c45c1500820fcf873ecce716c9dcd`. Set `QUEUE` to the directory containing `18-listview` and `19-run-ends`. Run from the directory containing [wasm32.py](wasm32.py) and [check32.rs](check32.rs) with a new output path.

```bash
RUSTUP_TOOLCHAIN=1.101.0 python3 wasm32.py "$BASE" "$QUEUE" "$OUT/arrow-wasi"
```

For a nonstandard Cargo cache, add `--checked /path/to/num-traits-0.2.19/src/ops/checked.rs`. The script checks the source identities, applies both diffs to copies in the output directory and extracts the changed code with the original integer conversions, byte-slice implementation and checked addition. It compiles with overflow checks enabled.

## Coverage

- **19.** The actual `build_extend_arrays` helper matched the exact interval reference on 33,600 nonempty requests across 800 layouts. In 9,630 calls, the visible last run ended beyond the 32-bit index limit. The checks compared native-endian run-end bytes and physical child ranges. The intentionally narrowed search selected index 2 in place of 0. Int16, Int32 and Int64 destination overflow returned the expected error. Empty requests bypass the helper in Arrow and are excluded here.
- **18.** The exact child selection and offset loop ran with 4,872 cases for each signed offset width plus two extra Int64 boundary cases. Logical lengths represent the children without allocating billions of values. The checks cover full and trimmed spans, overlap, empty rows, offset overflow, length overflow and high source indices.

The extracted-code harness supplies small types for views, child lengths, errors and offset storage. It omits the full Arrow runtime, including array validation, allocation behavior, null buffers and final child assembly. This is a WASI check of the extracted code. Native i686 execution remains unverified.

## Public Arrow APIs on WASI

[public32.py](public32.py) runs the public-API probes against the actual Arrow crates on a target with a four-byte `usize`. Use Python 3.11 or newer, Rust 1.101.0 with the `wasm32-wasip1` standard library, Node.js 24.22.3 and a Cargo cache containing the locked dependencies. Set `CARGO_HOME` if the cache is in a nonstandard location. The script builds offline.

For a fresh toolchain, install the target first. If the local cache is
empty, fetch the pinned workspace dependencies once while online. Reuse
the same Cargo home for the offline build.

```bash
rustup target add --toolchain 1.101.0 wasm32-wasip1
cargo +1.101.0 fetch --locked --manifest-path "$BASE/Cargo.toml"
```

Follow the [checkout instructions](../../README.md#replay) separately for [18-listview](../../18-listview/) and [19-run-ends](../). Each `AFTER` tree should contain only that case's patch. Run once per pair, using a fresh output path outside both checkouts and other Cargo workspaces.

```bash
export RUSTUP_TOOLCHAIN=1.101.0
python3 "$CASE/../19-run-ends/wasm/public32.py" "$CASE" "$BASE" "$AFTER" "$OUT/public32"
```

Append `--prepare-only` to check the inputs and generate the two local packages without compiling or running them. Use a new output path for the full run. The script checks SHA-256 identities for the probes, both patched paths, Arrow's native integer conversions, workspace manifest and lockfile. Each side gets its own source directory, copy of Arrow's lockfile and fresh build target. Cargo prunes the copied lock and adds the local package. Before running each binary, the script checks the resolved dependency names, versions, sources and checksums against the original copy. It also requires both sides to select the same dependencies. Probe output is saved under `base/` and `after/`.

For the recorded checks, we used `--prepare-only` and compared these
inputs with those of the already compiled WASI binaries. Then we ran the
same lock checks and executed the binaries again. The two baseline builds
shared a Cargo target directory. Each pair resolved the same dependencies
on both sides, 65 for ListView and 18 for run ends. The replay above builds
each side in its own directory.

- **18.** [controls.rs](../../18-listview/proposals/controls.rs) checks nine concatenations, child lengths, a nonempty null and retention of the out-of-line Utf8View buffer. The patched branch also checks cumulative child length overflow and an Int32 source offset at its limit. The Int64 maximum source offset case requires 64-bit indices and is skipped here. Timing lines from these debug runs have no performance significance.
- **19.** [oracle.rs](../oracle.rs) checks 648,960 requests across Int16, Int32 and Int64 per side. [wide_tail.rs](../wide_tail.rs) uses Int64 run ends beyond the 32-bit index range. The patched branch must complete it on a 32-bit target. In the recorded WASI runs, both sides passed the row oracle. The original code panicked when converting the wide end at `arrow-data/src/transform/run.rs:90:53`. The revised version passed the wide-tail check. The script requires the specific failed `Option::unwrap()` at that location on the original tree. An unrelated failure or a missing panic fails the replay.

These are focused public-API checks under WASI. The extracted-code checks above retain their own boundary coverage. Native i686 and the full Arrow test suites on 32-bit targets remain unverified.
