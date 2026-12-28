# Upstream clones and pinned commits

Upstream clones are disposable. The source revisions and the [choice of patches](../implementation/arrow-rs-sort-sliced/)
identify the exact inputs. Local scratch commit IDs in the raw data are labels for those builds.
Recreating them with different commit metadata produces different IDs but the same trees.

## apache/arrow-rs (the selected contribution)

| What | Value |
|---|---|
| Upstream | https://github.com/apache/arrow-rs |
| Pinned main | `11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a` (2026-12-25; "bench(arrow): expand minify_kernels benchmarks for follow-up work (#12897)") |
| Newer main seen | `1ab61900` on 2026-12-25 06:53 UTC, two commits ahead; neither touches the changed files; both diffs apply cleanly and pass the arrow-ord checks there |
| Recheck | [`aa1980e4f29f03b730d1448a38985508e10cfe28`](https://github.com/apache/arrow-rs/commit/aa1980e4f29f03b730d1448a38985508e10cfe28) on 2026-12-27, 20 commits ahead of the pin. Both target files are unchanged. See [verification](../reviews/arrow-rs-sort-sliced/round2/verification.md). |
| Toolchain | `rust-toolchain.toml` pins Rust 1.100.1 on the original revision and 1.101.0 on the December 27 revision. |
| Benchmark commit | pinned main + `../implementation/arrow-rs-sort-sliced/0001-bench.diff` (local scratch commit `7271767d`) |
| Fix commit | benchmark commit + `../implementation/arrow-rs-sort-sliced/0002-fix.diff` (local scratch commit `e4a107be`, branch `sort-sliced-list-v4`; earlier versions `17495e6b` and `7d96ae01`, tagged `fix-v3`) |

The [standalone program](../pull-requests/arrow-rs-sort-sliced/reproducer/) uses released
crates, independent of these Git checkouts. Both 60.2.0 and [60.3.0](https://github.com/apache/arrow-rs/tree/f48bc8391a522ed95407f84bae34abffa0dc5cb9)
have the same `arrow-ord/src/sort.rs` as the unmodified main snapshots.
The two manifests use separate checked-in lockfiles.

## Recreate a pair of trees

Start at the root of Oss with Git, a configured local commit identity and Rustup.
The commands below select the [List and LargeList pair](../implementation/arrow-rs-sort-sliced/list-only/).
For the wider version 4 pair, set `variant=v4` for the December 27 run or
`variant=v4-original` for the December 25 run. Pick one before applying either diff.
The commands use a fresh temporary directory. The benchmark is present on both sides.

```bash
set -eu
variant=list-only
oss="$PWD/oss-engineering"
patches="$oss/implementation/arrow-rs-sort-sliced"
revision=aa1980e4f29f03b730d1448a38985508e10cfe28
case "$variant" in
    list-only) patches="$patches/list-only" ;;
    v4) ;;
    v4-original) revision=11f2fdb645ef749c1ee5094d3f7cb4a668ccea9a ;;
    *) echo "Unknown variant" >&2; exit 1 ;;
esac
work=$(mktemp -d)
git clone https://github.com/apache/arrow-rs.git "$work/base"
git -C "$work/base" switch --detach "$revision"
git -C "$work/base" apply --index "$patches/0001-bench.diff"
git -C "$work/base" commit -qm "Local benchmark baseline"
git -C "$work/base" worktree add --detach "$work/cand" HEAD
git -C "$work/cand" apply --index "$patches/0002-fix.diff"
git -C "$work/cand" commit -qm "Local validation of list sort $variant"
git -C "$work/cand" submodule update --init
git -C "$work/base" rev-parse 'HEAD^{tree}'
git -C "$work/cand" rev-parse 'HEAD^{tree}'
```

Use the tree IDs below to verify the content before building. Scratch commits were
created locally and are absent from upstream. The first two rows below are rebuilds of
the December 25 source trees. The recorded December 25 raw runs used `7271767d` and `e4a107be`.

| Upstream | Contents | Local commit | Git tree |
|---|---|---|---|
| `11f2fdb6` | benchmark | `cf667537` | `920bac4c7f9c8af664343844dfba89f69cf75a7c` |
| `11f2fdb6` | benchmark and version 4 | `6c575a7f` | `c58464c22f798aea043fa9e955e4bf96e9304691` |
| `aa1980e4` | benchmark | `e9b9a5e9` | `7260d436435354dc75e17c6e4a85da272f4dea67` |
| `aa1980e4` | benchmark and version 4 | `eabdb1a0` | `9afb7d0735cf71a4686f68a59a2c64df417ee485` |
| `aa1980e4` | List-only benchmark | `b49b9ba5` | `d0d84fe2cc6b56102b134168145029fc5df8aae1` |
| `aa1980e4` | List-only benchmark and fix | `35ca7bba` | `f9389e38e2c591fddca76c8cdff88de957403778` |
| `11f2fdb6` | List-only benchmark | temporary index | `4a31c3894f0b623b5e49dc3abaf843b7ed13c905` |
| `11f2fdb6` | List-only benchmark and fix | temporary index | `45d532506659b08d31dcf814376956f05f5b715b` |
| `11f2fdb6` | version 4 plus [conditional.diff](../investigations/arrow-rs-sort-sliced/final/conditional.diff) | `592c2409` | `f0c50e890eafbc065242a7bd4ff97aa89d6b42dc` |
| `11f2fdb6` | version 4 plus [select.diff](../investigations/arrow-rs-sort-sliced/final/select.diff) | `6fca0f76` | `cb920ff364d6fe6ff8d4439be3a53f7fbafaf947` |
| `aa1980e4` | version 4 plus [endpoints.diff](../investigations/arrow-rs-sort-sliced/final/endpoints.diff) | `f8d40d4a` | `46810cb4cf1885b5b124075a8326f7d5e9ea2312` |
| `aa1980e4` | version 4 plus [combined.diff](../investigations/arrow-rs-sort-sliced/final/combined.diff) | `74b22f14` | `e371be2ce61f60e611a40f38a12a76697e5946db` |
| `aa1980e4` | combined experiment plus [bound.diff](../investigations/arrow-rs-sort-sliced/final/bound.diff) | `f007dd33` | `bfcd4cd6b26bcc462112e5817d923566a65d1531` |

The last five rows are experiments. Apply the first four to separate copies of
version 4 on their indicated revisions. The last one builds on the combined
experiment. Keep the experiments out of the proposed upstream commits. The
List-only tests and measurements use `aa1980e4` exclusively.

### Check the patch files without building Arrow

With a local Arrow repository containing both source revisions, use the
[verification script](verify_arrow_patches.py) from the Oss root. Substitute the
path to that repository. A shallow clone may lack the older commit.

```bash
python3 oss-engineering/repositories/verify_arrow_patches.py /path/to/arrow-rs
```

The script reads committed Git objects. It applies each diff in a temporary Git
index, checks the file changed and compares all thirteen tree IDs with the table.
It leaves your checkout, index and branch alone. It does not build or run code.

For future upstream checks, fetch `origin/main` and inspect
`git diff "$revision" origin/main -- arrow-ord/src/sort.rs arrow/benches/sort_kernel.rs`.
Reapply the two diffs in a new directory and rerun the tests, including when those
two files have no changes. Other code and the toolchain can still affect the result.

## Earlier experiments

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
