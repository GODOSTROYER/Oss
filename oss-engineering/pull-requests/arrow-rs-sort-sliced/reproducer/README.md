# Reproduce repeated ranking on released Arrow

Both manifests build [one source file](src/main.rs). The default pins the release
used in the original investigation. The second pins
[60.3.0](https://github.com/apache/arrow-rs/releases/tag/60.3.0), published on
December 26. Run these commands from this directory with Rustup and Rust 1.100.1.

```bash
cargo +1.100.1 run --locked --release
cargo +1.100.1 run --locked --release --manifest-path 60.3.0/Cargo.toml
```

Each lockfile also pins `arrow-ord` and the other Arrow crates. To check the resolved
versions, run `cargo +1.100.1 tree --locked -i arrow-ord` with the same manifest.
The [issue for the narrower pair](../list-only-draft.md) uses 60.3.0 and the
[broader draft](../issue-draft.md) uses 60.2.0.

The program times a single array with 262,144 rows and then 32 independent
8,192-row slices. The slices divide the original rows into different sort groups.
Each slice uses 32,768 values but the assertion checks that `values().len()` is
1,048,576 for **every** slice. To compare actual before and after times, use the
[paired benchmarks](../../../benchmarks/candidate/arrow-rs-sort-sliced-list-only.md).
The reproducer alone cannot establish a patch speedup.

| Arrow release | Crates named `arrow` or `arrow-*` in the lock | Raw runs |
|---|---:|---|
| 60.2.0 | 15 | [Original](../../../benchmarks/raw-results/arrow-rs-sort-sliced/reproducer-arrow-60.2.0.txt) and [repeat](../../../benchmarks/raw-results/arrow-rs-sort-sliced/follow-up/reproducer-arrow-60.2.0.txt) |
| 60.3.0 | 16 | [Follow-up](../../../benchmarks/raw-results/arrow-rs-sort-sliced/list-only/reproducer-arrow-60.3.0.txt) |

The `arrow-ord/src/sort.rs` file in both downloaded crates and the unpatched
December 27 main snapshot had the same SHA-256 digest.

```text
4b07b2488ad1ebedd14f590bfc1ef50ef9ba948a239740c79e45bc1a3afbc074
```

There are changes elsewhere. [#12742](https://github.com/apache/arrow-rs/pull/12742)
changed how `ArrayData::get_slice_memory_size` accounts for a List or Map. That
change is present in `arrow-data` 60.3.0. It could affect downstream decisions
about when to compact a batch. The [DataFusion investigation](../../../investigations/arrow-rs-sort-sliced/downstream/REPORT.md)
used 60.2.0. Its observations cannot establish an effect on applications using
the newer release.
