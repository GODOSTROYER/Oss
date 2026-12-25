# arrow-rs #11082 research harness

Private research code, not a patch. Upstream pin: apache/arrow-rs 7b381758240021becd5c37aa543eca807419b77a (60.3.0), base64 0.23.1, rustc 1.100.1.

Needs the pinned clone at /home/user/upstream/apache__arrow-rs-b64 (path dependencies). Always set `CARGO_TARGET_DIR`; the build takes 0.5-7 min depending on machine load.

    cd harness
    export CARGO_TARGET_DIR=/home/user/upstream/apache__arrow-rs-b64/target-harness
    cargo build --release -j 2                      # glibc malloc
    cargo build --release -j 2 --features jemalloc  # or mimalloc; build separately, copy the binary
    B=$CARGO_TARGET_DIR/release/b64-harness
    $B equiv                    # prototypes == current kernels, 840 cases + garbage under nulls
    $B slices                   # decode one array in k slices: bytes requested, ms, minor faults
    $B retained current 256     # keep all slice outputs alive: live bytes, RSS, get_array_memory_size
    $B retained valid 256
    $B nulls                    # hidden-null encode/decode, produced with the real `nullif` kernel
    $B overflow                 # all-null i32 array with 1.65e9 hidden bytes
    perf record -e cpu-clock -g $B perf

    python3 -I census.py x      # crates.io census of arrow_cast::base64 callers (reads crates as data)

`alloc_bytes`, `alloc_over_input` and live bytes are deterministic (counting global allocator).
Millisecond columns were taken on a shared 4-vCPU VM at load average about 15: indicative only.
Outputs are in results/ and census-output.txt. The mimalloc slices run hit a 50 s timeout and stops at 1,048,576 rows.
`src/kernels.rs` holds the prototypes: decode_window, decode_valid, encode_valid.
