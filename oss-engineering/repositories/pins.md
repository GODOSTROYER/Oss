# Upstream clones and pinned commits

The clones live outside this repository (`/home/user/upstream/` in the session container) and are
lost when the container is reclaimed. Everything needed to rebuild them is here and in
`../implementation/`. Nothing was ever pushed from these clones.

## apache/arrow-rs (the selected contribution)

| What | Value |
|---|---|
| Upstream | https://github.com/apache/arrow-rs |
| Pinned main | `11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a` (2026-12-25; "bench(arrow): expand minify_kernels benchmarks for follow-up work (#12897)") |
| Newer main seen | `1ab61900` on 2026-12-25 06:53 UTC, two commits ahead; neither touches the changed files; both diffs apply cleanly and pass the arrow-ord checks there |
| Toolchain | Rust 1.100.1, from the repository's `rust-toolchain.toml` |
| Benchmark commit | pinned main + `../implementation/arrow-rs-sort-sliced/0001-bench.diff` (local scratch commit `7271767d`) |
| Fix commit | benchmark commit + `../implementation/arrow-rs-sort-sliced/0002-fix.diff` (local scratch commit `e4a107be`, branch `sort-sliced-list-v4`; earlier versions `17495e6b` and `7d96ae01`, tagged `fix-v3`) |

Recreate both trees:

```bash
git clone https://github.com/apache/arrow-rs.git arrow-rs && cd arrow-rs
git checkout -b sort-sliced-list-bench 11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a
git apply /path/to/oss-engineering/implementation/arrow-rs-sort-sliced/0001-bench.diff
git commit -qam "bench(arrow): add sliced list benchmarks to sort_kernel"
git worktree add -b sort-sliced-list ../arrow-rs-fix sort-sliced-list-bench
cd ../arrow-rs-fix
git apply /path/to/oss-engineering/implementation/arrow-rs-sort-sliced/0002-fix.diff
git commit -qam "perf(arrow-ord): rank only the visible child values when sorting lists"
```

The baseline for every comparison is the benchmark commit, not plain main, so that both sides
have the same benchmark file.

Other local branches that existed in the session (kept only as diffs in this repository):

| Branch | Content | Where the diff is |
|---|---|---|
| `sort-sliced-list-a` | First implementation (Option A) | `../investigations/arrow-rs-sort-sliced/impl-a/0002-fix.diff` |
| `sort-sliced-list-b` | Second implementation with a `nullif` mask for list views | `../investigations/arrow-rs-sort-sliced/impl-b/0002-fix.diff` |
| `sort-large-dictionary` | Dictionary prototype (separate, needs rework) | `../investigations/arrow-rs-sort-sliced/dict/` and `dict/review/mask.diff` |

## Other repositories examined during research

Shallow clones were made for the deep evaluations (Calcite, Pinot, Spark, Airflow, Dagster,
Prefect, Vortex, Hugging Face datasets and tokenizers, Polars, zarr-python, delta-kernel-rs,
Karpenter, Ballista, Ray). The commit each evaluation used is recorded in its dossier under
`../research/dossiers/` and in the matching folder under `../investigations/`. No changes were
kept in those clones apart from the throw-away prototypes described there.
