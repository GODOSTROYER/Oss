#!/usr/bin/env bash
# Compare the actual pull request, its parent and a local projection onto the pinned target.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo "usage: bash replay.sh ZARR_CHECKOUT NEW_OUTPUT_DIR" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
queue=${ZARR_CASE:-$(dirname "$here")}
repo=$(realpath "$1")
out=$(realpath -m "$2")
parent=aecf8c5fc06332046e1c29d33d7eba0e99a6ba79
head=c889a06e82fc34cbd62665af4300b770c8d34887
target=0627deecb24f2c51db3a792525965c535e9b69e2
codec=src/zarr/codecs/_v2.py
tests=tests/test_v2.py
portable=tests/test_codecs/test_v2_cancellation.py
reference=tests/test_codecs/test_v2_threading.py
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTEST_ADDOPTS="" PYTHONPYCACHEPREFIX="$out/pycache" PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 RAYON_NUM_THREADS=1
export GIT_NO_LAZY_FETCH=1 TMPDIR="$out/tmp" HYPOTHESIS_STORAGE_DIRECTORY="$out/hypothesis"
export RUFF_CACHE_DIR="$out/ruff" COVERAGE_FILE="$out/.coverage"
unset PYTHONDONTWRITEBYTECODE PYTHONOPTIMIZE PYTHONPATH
umask 077
mkdir "$out"
cd "$out"
mkdir "$TMPDIR" reference
python - <<'PY'
from importlib.metadata import version
import platform
print("Python", platform.python_version())
for package in ("zarr", "numpy", "numcodecs", "pytest", "pytest-asyncio", "hypothesis", "coverage"):
    print(package, version(package))
PY
ruff --version
version_file=$(python -IB -c 'from importlib.metadata import distribution; print(distribution("zarr").locate_file("zarr/_version.py"))')
for name in parent inline target; do
    case $name in
        parent) rev=$parent ;;
        inline) rev=$head ;;
        target) rev=$target ;;
    esac
    echo "$name $rev"
    mkdir "$name"
    git -C "$repo" archive "$rev" -- src tests changes pyproject.toml README.md | tar -xf - -C "$name"
    cp "$version_file" "$name/src/zarr/_version.py"
done
git -C "$repo" cat-file commit "$head" | grep -Fx "parent $parent"
git -C "$repo" diff --no-ext-diff --no-textconv "$parent" "$head" > upstream.diff
git -C "$repo" diff --stat "$parent" "$head"
cp -R target projected
(cd projected && git apply --whitespace=error ../upstream.diff)
for file in changes/4293.misc.md "$codec" "$tests"; do cmp "projected/$file" "inline/$file"; done

# The standalone checks apply unchanged to the target, parent and both PR trees.
for name in parent target inline projected; do
    (cd "$name" && git apply --check --whitespace=error "$here/tests-only.diff" &&
        git apply --whitespace=error "$here/tests-only.diff")
done
for pair in 'inline cooperative' 'projected adjusted'; do
    read -r source destination <<< "$pair"
    cp -R "$source" "$destination"
    (cd "$destination" && git apply --check --whitespace=error "$here/checkpoint.diff" &&
        git apply --whitespace=error "$here/checkpoint.diff")
done
for file in "$codec" "$tests"; do cmp "cooperative/$file" "adjusted/$file"; done
sha256sum {inline,cooperative}/"$codec" inline/"$tests" target/"$portable"
for name in parent inline cooperative projected adjusted; do cmp "target/$portable" "$name/$portable"; done
(cd cooperative && ruff format --check "$codec" "$portable" && ruff check "$codec" "$portable")

# Select three historical read checks for replay. No historical codec is installed.
(cd reference && git apply --include="$reference" "$queue/cooperative/cooperative.diff")

run() {
    local variant=$1 id=$2 rc=0
    shift 2
    local log="$out/$variant-$id.log"
    (
        cd "$out/$variant"
        export PYTHONPATH="$out/$variant/src"
        python - "$@" <<'PY'
import os
from pathlib import Path
import sys
import pytest
from zarr.codecs import _v2

assert Path(_v2.__file__).samefile(Path(os.environ["PYTHONPATH"], "zarr/codecs/_v2.py"))
sys.exit(pytest.main(["-q", "-p", "pytest_asyncio.plugin", "-o", "addopts=", "--tb=short", "-c", "pyproject.toml", *sys.argv[1:]]))
PY
    ) > "$log" 2>&1 || rc=$?
    echo "$variant $id"
    tail -n1 "$log"
    case "$variant-$id" in
        inline-v2|projected-v2)
            [[ $rc == 1 ]]
            grep -Fq '2 failed, 95 passed' "$log"
            [[ $(grep -c '^E .*DID NOT RAISE CancelledError' "$log") == 2 ]]
            for op in decode encode; do
                grep -F "FAILED $portable::test_uncompressed_fused_batch_can_be_cancelled[$op]" "$log"
            done ;;
        inline-views)
            [[ $rc == 1 ]]
            grep -Fq '1 failed, 2 passed' "$log"
            grep -F 'DID NOT RAISE CancelledError' "$log"
            grep -F '::test_v2_fused_decode_yields_to_cancellation' "$log" | grep '^FAILED' ;;
        *)
            [[ $rc == 0 ]]
            case $id in
                original) grep -Fq '2 passed' "$log" ;;
                v2) grep -Fq '97 passed' "$log" ;;
                views) grep -Fq '3 passed' "$log" ;;
            esac ;;
    esac
}
for name in parent target; do
    run "$name" original "$portable"
done
for name in inline cooperative projected adjusted; do run "$name" v2 "$tests" "$portable"; done
echo 'variant path slots concurrency views_before_callback outcome' > reads.log
for name in inline cooperative; do
    run "$name" views "../reference/$reference::test_v2_raw_decode_is_a_view" \
        "../reference/$reference::test_v2_fused_decode_yields_to_cancellation"
    PYTHONPATH="$out/$name/src" python "$queue/current/in_flight.py" "$out" "$name" >> reads.log
    PYTHONPATH="$out/$name/src" python "$here/writes.py" "$out" "$name" | tee "$name-writes.log"
done
cmp reads.log "$queue/current/in-flight.log"
echo 'All 36 read rows matched the reference.'
grep ' fused ' reads.log

(
    cd cooperative
    export PYTHONPATH="$PWD/src"
    python -m coverage run --branch --include='*/zarr/codecs/_v2.py' -m pytest \
        -q -p pytest_asyncio.plugin -o addopts= "$tests" "$portable"
    python - <<'PY'
from pathlib import Path
import coverage

path = Path("src/zarr/codecs/_v2.py")
data = coverage.Coverage()
data.load()
line_numbers = [n for n, row in enumerate(path.read_text().splitlines(), 1) if row.strip() == "await asyncio.sleep(0)"]
_, executable, _, missed, _ = data.analysis2(str(path))
print("Covered checkpoints", sorted(set(line_numbers) & set(executable) - set(missed)))
assert len(line_numbers) == 2 and set(line_numbers) <= set(executable) - set(missed)
PY
)
if [[ ${FULL:-0} == 1 ]]; then
    native=(tests/test_codecs tests/test_codec_pipeline.py tests/test_decode_limit.py tests/test_v2.py
            tests/test_pipeline_parity.py tests/test_fused_pipeline.py tests/test_codec_pipeline_suite.py)
    (
        cd "$out/cooperative"
        export PYTHONPATH="$PWD/src"
        python -m pytest -q -p pytest_asyncio.plugin -o addopts= --tb=short -rs "${native[@]}"
    ) > "$out/native.log" 2>&1 || { tail -n25 "$out/native.log" | cut -c1-175; exit 1; }
    tail -n12 "$out/native.log" |cut -c1-175
fi
