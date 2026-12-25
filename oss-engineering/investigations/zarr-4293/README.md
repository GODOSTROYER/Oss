# zarr-python #4293 probes

Upstream commit ad1d93df54541353049baa5f50619c04b0e4c9a5 (2026-12-23). Python 3.13.18, numpy 2.5.5, numcodecs 0.18.0.
The zarr 3.5.0 wheel has the same `src/zarr` as that commit (only `_version.py` differs), so it serves as "main".

Setup:

    V=/home/user/venvs/zarr-4293
    for v in 3.2.1 3.3.0 3.5.0; do uv venv -p 3.13 $V/v$v; uv pip install -p $V/v$v/bin/python zarr==$v; done
    git clone /home/user/upstream/zarr-developers__zarr-python $V/src   # then: git apply option_a2_guarded.patch
    uv venv -p 3.13 $V/main; uv pip install -p $V/main/bin/python -e $V/src

| File | What it does |
|---|---|
| `count_hops.py` | deterministic: `asyncio.to_thread` calls per chunk, codec vs store. `$V/v3.5.0/bin/python count_hops.py` |
| `bench.py` | one variant per process, prints JSON. `python bench.py LABEL CASE STORE CHUNK_BYTES REPS TOTAL_BYTES`; env `FUSED=1`, `INLINE_BELOW=N` |
| `run_matrix.sh` -> `results.jsonl` | 3.2.1 / main / option A1 / Fused, interleaved, 5 rounds (~11 min) |
| `cpu_repeat.sh` -> `results_a2.jsonl` | 3.2.1 / main / option A2, 9 rounds (~7 min) |
| `run_zstd.sh` -> `results_zstd.jsonl` | default v3 zstd: thread vs always inline (option B prototype) |
| `summarize.py` | `python summarize.py FILE.jsonl` |
| `micro.py` | cost of `_encode_sync` / `_decode_sync` vs an empty `to_thread` round trip |
| `loop_lag.py` -> `loop_lag_a1.txt`, `loop_lag_a2.txt` | longest stall of the shared event loop during one large chunk |
| `ctx_switches.txt` | getrusage context switches for 1000 chunks |
| `option_a1_always_inline.patch` | restores 3.2.1 behaviour |
| `option_a2_guarded.patch` | recommended shape: decode inline, encode inline below 1 MiB |
| `test_v2_thread_hops.py` | prototype regression test (4 of 6 cases fail on main, all pass with A2) |

The patches are private prototypes for measurement. The timed A2 runs used an equivalent earlier spelling of the size check (`.nbytes`).
The machine was shared (load average 12 to 19 on 4 vCPU): timings are indicative only.
