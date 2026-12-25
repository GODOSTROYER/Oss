# hf-datasets-formatters: scripts
Upstream: huggingface/datasets @ adb6f8cb62607f6f13440a474a4b02877f81fc72 (5.2.1.dev0), Python 3.13.
Venvs: `uv venv A --python 3.13; uv pip install --python A/bin/python datasets jax transformers pytest "setuptools<80"`,
       `uv venv B --python 3.13; uv pip install --python B/bin/python datasets tensorflow-cpu transformers pytest "setuptools<80"`.
SRC = `<clone>/src` (main) or a copy of the clone with `prototype.diff` applied (`git apply prototype.diff`).

    PYTHONPATH=$SRC A/bin/python edge_cases.py numpy        # also jax, jax64; tf with venv B
    PYTHONPATH=$SRC A/bin/python edge_old_vs_new.py numpy > out.txt   # run on both trees, then diff
    PYTHONPATH=$SRC A/bin/python bench_formatters.py numpy  # also jax; tf with venv B; prints call counts
    PYTHONPATH=$SRC A/bin/python bench_streaming_tokenize.py 1000 None numpy   # needs network (IMDB + tokenizer)
    PYTHONPATH=$SRC A/bin/python jax_checks.py
    XLA_FLAGS=--xla_force_host_platform_device_count=2 PYTHONPATH=$SRC A/bin/python jax_device.py

`prototype.diff` is a feasibility prototype by an AI agent, not a submission. The human must write and defend their own.
