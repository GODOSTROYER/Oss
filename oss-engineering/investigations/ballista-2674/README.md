# ballista-2674: scripts

Research model, not a Ballista build. Upstream pinned at dae068a06615ccc109d9a37af7bbe505a4ee1b6b.

- `pipelined_model/`: copies the hash path of `pipelined/writer.rs` (Apache-2.0) onto the real `BatchPartitioner` (DataFusion 56.0.0) and `BatchCoalescer` (arrow 60.2.0). No registry, Flight, compression or upstream operators.
- `convoy_sim.py`: deterministic lock model on dedicated cores, fed with the measured CPU costs.
- `run.sh`: sections A to D. `results.txt`: all raw output, sections A to F.

```sh
cd pipelined_model && CARGO_TARGET_DIR=/tmp/pm cargo build --release -j 2
../run.sh /tmp/pm/release/pipelined_model
# E
for o in 16 64 200; do /tmp/pm/release/pipelined_model variant=shared inputs=1 outputs=$o batches=800; done
# F
python3 ../convoy_sim.py 382 16:34; python3 ../convoy_sim.py 450 64:14; python3 ../convoy_sim.py 600 200:7.6
```

Sections A to D ran before the thread-CPU counters (`held_cpu_ms`, `split_cpu_ms`) were added, so those lines lack them.

Caveats: the machine had load 13 to 17 on 4 vCPU, so the process got well under 4 cores. Wall times and `wait_ms` are not evidence. Row counts, lock counts, allocated bytes and batch counts are.
The `indices` variant uses its own hash seed and a plain modulo, so its CPU numbers are not strictly comparable.
