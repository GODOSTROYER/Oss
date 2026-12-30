#!/usr/bin/env bash
# Compile both revisions, require the expected process exits and check their logs.
set -euo pipefail
if [[ $# != 3 ]]; then
    echo "Usage: bash $0 BASE AFTER NEW_OUTPUT_DIR" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
out=$(realpath -m "$3")
mkdir "$out"
bash "$here/build.sh" "$1" "$2" "$out/build" >"$out/compile.log" 2>&1 || {
    tail -n 20 "$out/compile.log" >&2
    exit 1
}
for mode in tests Boundary ShapeChecks ScalarChecks SanityCheck GrowthTrace OtherSites FailingDefs; do
    for side in after base; do
        log="$out/$mode-$side.log"
        expected=0
        if [[ $mode == tests && $side == base ]]; then expected=1; fi
        rc=0
        bash "$here/run.sh" "$out/build" "$side" "$mode" >"$log" 2>&1 || rc=$?
        echo "$mode $side rc=$rc" | tee -a "$out/status.log"
        if [[ $rc != "$expected" ]]; then
            tail -n 20 "$log" >&2
            exit 1
        fi
    done
done
python3 -B "$here/compare.py" "$out" --profile "${SPARK_PROFILE:-original}"
python3 -B "$here/compare_scalar.py" "$out"
python3 -B "$here/compare_growth.py" "$out"
python3 -B "$here/test_compare_scalar.py" "$out/ScalarChecks-base.log" "$out/ScalarChecks-after.log"
python3 -B "$here/test_compare_growth.py" "$out"
