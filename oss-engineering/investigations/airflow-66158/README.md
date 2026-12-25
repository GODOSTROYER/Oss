# airflow-66158 reproduction

Upstream: apache/airflow `7e1891b9daf8131ab3ed29ee3f72fef916b64dd3` (main, 2026-12-24). Python 3.13, structlog 26.1.0, msgspec 0.23.0.
Dependencies come from the released 3.4.1 wheels; the code under test comes from the pinned clone.

```bash
D=/home/user/Oss/oss-engineering/investigations/airflow-66158
# run uv from outside the clone (its uv.toml requires a newer uv)
uv venv --python 3.13 /home/user/venvs/airflow-66158
uv pip install --python /home/user/venvs/airflow-66158/bin/python apache-airflow-task-sdk==1.4.1 apache-airflow-core==3.4.1
export OVERLAY=$(mktemp -d)/overlay
$D/setup_overlay.sh /home/user/upstream/apache__airflow $OVERLAY
cd $D
./run.sh count_ops.py                 # deterministic: recv calls, bytes scanned, bytes copied
./run.sh equivalence_fuzz.py          # variants hand over the same records as upstream
./run.sh e2e_triggerer.py 5           # supervisor CPU through the real TriggerRunnerSupervisor loop
./run.sh lost_line_demo.py            # large last line vs "finished" report (this is issue #78181)
./run.sh sibling_71721_masking.py     # sibling: per-line masking cost
```

`variants.py` patches the upstream function by text substitution and fails loudly if upstream changes.
`out_*.jsonl` are the recorded results. CPU times are indicative only (shared 4-vCPU VM); counts are exact.
