#!/usr/bin/env bash
# Replay both overlays using an existing Spark repository and a verified runtime.
set -euo pipefail
if [[ $# != 3 ]]; then
    echo "Usage: bash $0 SPARK_REPO CLASSPATH_FILE NEW_DIR" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd -P)
case_dir=$(dirname "$here")
src=$(cd "$1" && pwd -P)
file=$(realpath "$2")
out=$(realpath -m -- "$3")
case "$out/" in "$src/"*) echo 'Use a new directory outside the source tree' >&2; exit 2 ;; esac
mkdir "$out"
cd "$out"
python3 -B "$here/classpath.py" --classpath "$file"
SPARK_CP=$(python3 -B - "$file" <<'PY'
import os, sys
from pathlib import Path
p = Path(sys.argv[1])
print(os.pathsep.join(str(p.parent / x) for x in p.read_text().strip().split(os.pathsep)))
PY
)
export SPARK_CP JAVA_TOOL_OPTIONS=-XX:TieredStopAtLevel=1
for SPARK_PROFILE in matched master; do
    export SPARK_PROFILE
    if [[ $SPARK_PROFILE == matched ]]; then
        rev=5d4e105709ef41199da97c05136dfd7c4579b419
    else
        rev=90c2e97b3256b8fa3fe9415e58ba11a33bb2c8bc
    fi
    for side in base after; do
        dest="$out/$SPARK_PROFILE-$side"
        mkdir "$dest"
        git -C "$src" archive "$rev" sql/catalyst | tar -xf - -C "$dest"
        if [[ $side == after ]]; then
            (cd "$dest" && git apply --whitespace=error "$here/optimizer.diff")
        fi
    done
    replay="$out/$SPARK_PROFILE"
    bash "$case_dir/replay.sh" "$replay-base" "$replay-after" "$replay"
    python3 -B "$here/classpath.py" --classpath "$replay/build/classpath"
    bash "$case_dir/run-collapse.sh" "$replay/build" "$replay/collapse"
    python3 -B "$here/check.py" --capture "$replay" --profile "$SPARK_PROFILE" \
        --out "$replay-results"
    diff -u "$here/$SPARK_PROFILE.log" "$replay-results/$SPARK_PROFILE.log"
done
