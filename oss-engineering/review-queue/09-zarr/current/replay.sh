#!/usr/bin/env bash
# Read the exact commit and use a fresh output path outside any source checkout.
set -euo pipefail
if [[ $# != 3 ]]; then
    echo "usage: bash replay.sh CHECKOUT CASE_DIR NEW_OUTPUT_DIR" >&2
    exit 2
fi
repo=$(realpath "$1")
case_dir=$(realpath "$2")
out=$(realpath -m "$3")
here=$(cd "$(dirname "$0")" && pwd)
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTEST_ADDOPTS="" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 RAYON_NUM_THREADS=1
unset PYTHONOPTIMIZE PYTHONPATH
revision=0627deecb24f2c51db3a792525965c535e9b69e2
mkdir -- "$out"
mkdir "$out/clean"
git -C "$repo" archive "$revision" -- src tests changes pyproject.toml README.md | tar -xf - -C "$out/clean"
(
    cd "$out/clean"
    echo "Zarr $revision"
    sha256sum src/zarr/codecs/_v2.py
    git apply --check --whitespace=error "$case_dir/change.diff"
    git apply --check --whitespace=error "$case_dir/cooperative/cooperative.diff"
)
FULL=1 bash "$case_dir/cooperative/replay.sh" "$out/clean" "$out/results"
(
    cd "$out/results"
    test "$(grep -Ec '^FAILED .*::test_v2_codec_thread_dispatch\[' base.log)" = 8
    test "$(grep -Ec '^FAILED .*::test_v2_raw_decode_is_a_view\[' base.log)" = 2
    grep -F 'DID NOT RAISE CancelledError' inline.log
    sha256sum {base,inline,cooperative}/src/zarr/codecs/_v2.py
)
(
    cd "$out/results/cooperative"
    files=(src/zarr/codecs/_v2.py tests/test_codecs/test_v2_threading.py)
    ruff --version
    ruff format --check "${files[@]}"
    ruff check "${files[@]}"
)
export TMPDIR="$out/results/tmp" PYTHONHASHSEED=0
python -B "$case_dir/test_check_counts.py"
(
    echo "variant path slots concurrency views_before_callback outcome"
    for version in inline cooperative; do
        PYTHONPATH="$out/results/$version/src" python -B "$here/in_flight.py" "$out/results" "$version"
    done
) | tee "$out/in-flight.log"
(
    cd "$out/results/cooperative"
    export TMPDIR="$out/results/tmp" HYPOTHESIS_STORAGE_DIRECTORY="$out/results/hypothesis"
    echo "Buffer prototypes, CPU views, registry entry points and concurrency"
    PYTHONPATH="$out/results/cooperative/src" python -B -m pytest \
        -q -p pytest_asyncio.plugin -o addopts= -rs tests/test_codec_entrypoints.py \
        tests/test_buffer.py::test_async_array_prototype \
        tests/test_buffer.py::test_codecs_use_of_prototype \
        tests/test_buffer.py::test_numpy_buffer_prototype \
        tests/test_buffer.py::test_cpu_ndbuffer_getitem_returns_view \
        tests/test_buffer.py::test_cpu_buffer_as_scalar \
        tests/test_common.py::test_concurrent_iter_schedules_eagerly \
        tests/test_common.py::test_concurrent_foreach
) | tee "$out/prototypes.log"
