# ray-63812 scripts

Pinned: ray-project/ray `ed36ccdf82fc9afb65bef4b41193b5608a8cd428`, nightly wheel of the same commit
(`v1` and `v2` scheduler files byte-identical to the clone), Python 3.13.18. `PY=/home/user/venvs/ray-dev/bin/python`.
Times are process CPU time on a shared 4-vCPU VM (load average about 17), so indicative only. Counts are deterministic.

| Command (run from this directory) | Purpose |
|---|---|
| `$PY bench_v1.py 4000` | v1 `get_nodes_for`: time, `_fits` calls, sorted elements |
| `$PY bench_v1_e2e.py` | v1 `get_nodes_to_launch` with placement groups: `get_nodes_for` runs twice |
| `$PY prototype_v1.py --cases 3000` | exploratory v1 batching + randomized equivalence |
| `$PY bench_v2.py 8000 tasks2` | v2 with identical task demands |
| `$PY bench_v2_pg.py master` / `peek` | v2 with many placement groups, stock vs shallow-list experiment (output: `bench_v2_pg.out`) |

Tests: copy the test files out of the read-only clone to an empty directory `$T`, then
`PYTHONPATH=$PWD $PY -m pytest -q --noconftest -p no:cacheprovider --rootdir=$T -p plugin_paths [-p plugin_v2_peek | -p plugin_v1_batch] $T/<file>`.

The prototype and `plugin_v2_peek.py` are measurement aids, not patches to submit.
