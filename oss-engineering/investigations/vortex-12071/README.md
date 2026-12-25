# vortex #12071 probes

Upstream `vortex-data/vortex` at `dbb05aa271ab9a0039d73f29cf0e5c204e2f35a1` (2026-12-23), rustc 1.100.0,
clone at `/home/user/upstream/vortex-data__vortex`. Python probes use the PyPI wheel `vortex-data` 0.99.0.
Timings come from a VM shared with other builds: use them for direction only. The byte columns are deterministic.

```bash
S=/home/user/Oss/oss-engineering/investigations/vortex-12071; T=<scratch target dir>
# 1. push-down vs decode-first, 8 encodings x 8 ratios, plus skewed / nullable / bit-packed codes at 16:1
cd $S/probe && CARGO_TARGET_DIR=$T cargo build --release -j 2 --bin micro --bin alp_over_dict
taskset -c 2 $T/release/micro > $S/results/micro-runN.csv       # optional arg: encoding name filter
taskset -c 2 $T/release/alp_over_dict > $S/results/alp-over-dict.csv
# 2. the same probe on a patched tree (Dict::execute itself is then the decode-first path)
cd /home/user/upstream/vortex-data__vortex && git worktree add --detach ../vortex-data__vortex-12071-patched dbb05aa
cd ../vortex-data__vortex-12071-patched && git apply $S/prototype-option-b.diff
#   copy probe/, replace /vortex-data__vortex/ by /vortex-data__vortex-12071-patched/ in Cargo.toml, rebuild, rerun
cargo test -j 2 -p vortex-zigzag -p vortex-alp -p vortex-fastlanes --lib
cargo test -j 2 -p vortex-array --lib --features _test-harness -- take dict widen
cd $S && python3 summarize.py
# 3. which files contain this shape (TPC-H SF0.3, TPC-DS SF0.2, synthetic), default writer
uv venv -p 3.13 V && uv pip install -p V/bin/python vortex-data pyarrow duckdb numpy
V/bin/python census.py OUTDIR ; V/bin/python compress_shapes.py OUTDIR
```

- `micro-run1.csv` predates the `Packed` (bit-packed codes) case.
- `micro-run3-baseline.csv` was meant to be the patched run, but a wait-loop bug copied the baseline binary
  (confirmed identical with `cmp`). It is kept as a third baseline run.
- `not-run/e2e.rs` is an end-to-end file scan. It was never compiled: the full `vortex` crate build passed the
  20 minute limit on the shared machine.
- `perf-flat.txt` samples both arms of the probe, so its percentages understate the push-down hot spots.
- The prototype is not submission quality: it evaluates codes before testing the length (see the dossier).
