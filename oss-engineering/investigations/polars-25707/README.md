# polars-25707: scripts
Source read at pola-rs/polars 09801af683a14848180c37bd8a3166f6703ba6e5 (main, 2026-12-24). Polars was NOT built; PyPI wheels only.
Machine shared with other jobs (load 13-17 on 4 vCPU): timings are indicative; sizes, compat results and peak-heap figures are stable.

    for v in 1.35.2 1.36.1 2.2.0; do
      uv venv -p 3.13 $V/$v && uv pip install -p $V/$v/bin/python polars==$v numpy msgpack cloudpickle; done
    export POLARS_MAX_THREADS=2
    $V/$v/bin/python 01_reproduce.py [rows cols reps]   # pickle size/time, bytes per value, raw bytes
    $V/$v/bin/python 02_wire_compat.py                  # released wheel reads the proposed format (>=1.36.1)
    $V/$v/bin/python 03_scaling.py                      # CPU time and peak RSS by payload size

    # isolated codec model with the serde stack Polars pins; takes DataFrame.serialize() bytes
    $V/2.2.0/bin/python -c "import numpy as np, polars as pl; pl.DataFrame(np.random.default_rng(0).random((100_000,100)), schema=[f'c{i}' for i in range(100)]).serialize('f64.bin')"
    cd codec_bench && cargo build --release -j 2 && target/release/codec_bench f64.bin 5

codec_bench is an AI-written measurement model, not a patch. V = /home/user/venvs/polars-25707 here.
