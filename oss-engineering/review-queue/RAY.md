# Replaying the two Ray scheduler experiments

Ranks [16](16-ray-demand/) and [23](23-ray-groups/) use separate clean and
patched checkouts of the same revision. Prepare each as described in the
[queue](README.md#replay). Choose a fresh virtual environment per experiment.
The negative control uses the new tests on the original scheduler and is
expected to return a nonzero exit status. Run each step separately.

The original runs used CPython 3.12.14 on Linux x86-64. The dependencies
in [ray-requirements.txt](ray-requirements.txt) installed together with the
pinned wheel in an isolated environment and passed `uv pip check`. The
wheel is an upstream nightly and may eventually expire. Verify its digest
before installation. If unavailable, build the matching revision locally.

```bash
python3.12 -m venv "$OUT/venv"
source "$OUT/venv/bin/activate"
wheel=ray-3.0.0.dev0-cp312-cp312-manylinux2014_x86_64.whl
pin=$(git -C "$BASE" rev-parse --verify HEAD) &&
  curl -fL "https://s3-us-west-2.amazonaws.com/ray-wheels/master/$pin/$wheel" -o "$OUT/$wheel" &&
  echo "21ade91f0c818ad4d849c223ec9f4d2a1a9b56fa353e19ee7ed4609575e0be55  $OUT/$wheel" | sha256sum -c - &&
  python -m pip install -r "$CASE/../ray-requirements.txt" "$OUT/$wheel" &&
  python -m pip check
export HOME="$OUT/home" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 RAY_USAGE_STATS_ENABLED=0
mkdir -p "$HOME"
```

[The runner](ray_run.py) checks the installed commit and prints the hashes
of the selected scheduler sources. For v2 it also loads the paired gang
search implementation. It copies each test file to a scratch directory and
runs pytest with `--noconftest`. This covers Python scheduling logic using
the pinned native wheel. The isolated suites do not start a cluster.

The [additional cluster replay](16-ray-demand/cluster/) runs both schedulers
on six states from a local Ray session. It includes a portable fixture,
a live capture mode and a comparison at three worker caps. No native
runtime was built from source and no distributed workers were provisioned.

Use the individual handoffs for the workloads and measurements. Keep
assertions enabled. Run on an idle CPU when comparing process CPU times.
