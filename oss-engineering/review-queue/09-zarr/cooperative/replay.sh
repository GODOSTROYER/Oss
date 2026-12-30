#!/usr/bin/env bash
# Supply the untouched Zarr tree and a new scratch directory outside any Git tree.
set -euo pipefail
if [[ $# -ne 2 ]]; then
    echo "usage: bash replay.sh BASE NEW_DIRECTORY" >&2
    exit 2
fi
base=$(cd "$1" && pwd -P)
here=$(cd "$(dirname "$0")" && pwd -P)
parent=$(dirname "$here")
mkdir -- "$2"
out=$(cd "$2" && pwd -P)
export TMPDIR="$out/tmp" HYPOTHESIS_STORAGE_DIRECTORY="$out/hypothesis"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
unset PYTHONPATH PYTHONOPTIMIZE
mkdir "$TMPDIR"
version_file=$(python -I -c 'from importlib.metadata import distribution; print(distribution("zarr").locate_file("zarr/_version.py"))')
cd "$out"
mkdir base
cp -R "$base"/{src,tests,changes,pyproject.toml,README.md} base/
cp "$version_file" base/src/zarr/_version.py
cp -R base inline
cp -R base cooperative
(cd inline && git apply --whitespace=error "$parent/change.diff")
(cd cooperative && git apply --whitespace=error "$here/cooperative.diff")
cp -R inline incremental
(cd incremental && git apply --whitespace=error "$here/extra.diff")
diff -qr incremental cooperative

run_tests() {
    local variant=$1
    shift
    (cd cooperative && PYTHONPATH="$out/$variant/src" python -B -m pytest \
        -q -p pytest_asyncio.plugin -o addopts= "$@")
}

test_file=tests/test_codecs/test_v2_threading.py
for variant in base inline cooperative; do
    rc=0
    run_tests "$variant" "$test_file" > "$variant.log" 2>&1 || rc=$?
    echo "$variant"
    tail -n 1 "$variant.log"
    case "$variant" in
        base)
            test "$rc" = 1
            grep -Fq "10 failed, 11 passed" base.log
            ;;
        inline)
            test "$rc" = 1
            grep -Fq "1 failed, 20 passed" inline.log
            grep -F "FAILED $test_file::test_v2_fused_decode_yields_to_cancellation" inline.log
            ;;
        cooperative)
            test "$rc" = 0
            grep -Fq "21 passed" cooperative.log
            ;;
    esac
done

(
    cd cooperative
    export PYTHONPATH="$out/cooperative/src" COVERAGE_FILE="$out/.coverage"
    python -B -m coverage run --branch --include='*/zarr/codecs/_v2.py' -m pytest \
        -q -p pytest_asyncio.plugin -o addopts= "$test_file"
    python -B - <<'PY'
from difflib import SequenceMatcher
from pathlib import Path
import coverage

path = Path("src/zarr/codecs/_v2.py")
old = Path("../base", path).read_text().splitlines()
new = path.read_text().splitlines()
added = set()
for op, _, _, begin, end in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
    if op in {"replace", "insert"}:
        added.update(range(begin + 1, end + 1))
cov = coverage.Coverage()
cov.load()
_, lines, _, missed, _ = cov.analysis2(str(path))
stats = {n: s for n, s in cov.branch_stats(str(path)).items() if n in added}
print("Coverage.py", coverage.__version__)
print("Executable lines added to codec", sorted(added.intersection(lines)))
print("Uncovered executable lines added to codec", sorted(added.intersection(missed)))
print("Branches per added line (total, taken)", dict(sorted(stats.items())))
assert len(added.intersection(lines)) == 9
assert not added.intersection(missed)
assert len(stats) == 2 and all(taken == total for total, taken in stats.values())
PY
)
python -B "$here/cancellation.py" base inline cooperative > cancellation.log
diff -u "$here/cancellation.log" cancellation.log
python -B "$parent/compat.py" "$out/base" "$out/cooperative"
python -B "$parent/views.py" "$out/base" "$out/cooperative"
for variant in base cooperative; do
    PYTHONPATH="$out/$variant/src" python -B "$parent/responsiveness.py" --counts > "$variant.json"
done
python -B "$parent/check_counts.py" base.json cooperative.json --trees "$out/base" "$out/cooperative"
if [[ ${FULL:-0} == 1 ]]; then
    run_tests cooperative tests/test_codecs tests/test_codec_pipeline.py tests/test_decode_limit.py \
        tests/test_v2.py tests/test_pipeline_parity.py tests/test_fused_pipeline.py \
        tests/test_codec_pipeline_suite.py | tee suite.log
fi
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -IB "$here/timings.py" --collect base inline cooperative --file timings.csv | tee summary.log
python -IB "$here/timings.py" --file timings.csv | diff -u summary.log -
