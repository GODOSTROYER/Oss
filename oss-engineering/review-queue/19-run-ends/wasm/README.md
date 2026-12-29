# Arrow Rust 32-bit code-path check

This check uses Rust 1.101.0 with the `wasm32-wasip1` standard library, Node.js 24.22.3, Python 3, Git and the locally cached `num-traits` 0.2.19 source. No Cargo build or download is needed. The WebAssembly program requires a four-byte `usize` at run time.

Set `BASE` to a clean Arrow Rust tree at `39b2dd79476c45c1500820fcf873ecce716c9dcd`. Set `QUEUE` to the directory containing `18-listview` and `19-run-ends`. Run from the directory containing [wasm32.py](wasm32.py) and [check32.rs](check32.rs) with a new output path.

```bash
RUSTUP_TOOLCHAIN=1.101.0 python3 wasm32.py "$BASE" "$QUEUE" "$OUT/arrow-wasi"
```

For a nonstandard Cargo cache, add `--checked /path/to/num-traits-0.2.19/src/ops/checked.rs`. The script checks the source identities, applies both diffs to copies in the output directory and extracts the changed code with the original integer conversions, byte-slice implementation and checked addition. It compiles with overflow checks enabled.

## Coverage

- **19.** The actual `build_extend_arrays` helper matched the exact interval reference on 33,600 nonempty requests across 800 layouts. In 9,630 calls, the visible last run ended beyond the 32-bit index limit. The checks compared native-endian run-end bytes and physical child ranges. The intentionally narrowed search selected index 2 in place of 0. Int16, Int32 and Int64 destination overflow returned the expected error. Empty requests bypass the helper in Arrow and are excluded here.
- **18.** The exact child selection and offset loop ran with 4,872 cases for each signed offset width plus two extra Int64 boundary cases. Logical lengths represent the children without allocating billions of values. The checks cover full and trimmed spans, overlap, empty rows, offset overflow, length overflow and high source indices.

The harness supplies small types for views, child lengths, errors and offset storage. It omits the full Arrow runtime, including array validation, allocation behavior, null buffers and final child assembly. This is a WASI check of the extracted code. Native i686 execution remains unverified.
