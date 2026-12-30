#!/usr/bin/env bash
# Reuse the selected 13 suites, with the two extra production hunks first.
set -euo pipefail
[[ $# == 2 ]] || exit 2
src=$(realpath "$1")/master/build
mixed=$(realpath "$2")/after/classes
test -s "$mixed/org/apache/spark/sql/catalyst/optimizer/CollapseProject.class"
out=$(realpath "$2")/suites
mkdir "$out"
cp "$src/suites" "$out/suites"
test "$(wc -l < "$out/suites")" = 13
ln -s "$mixed" "$out/after"
ln -s "$src/checks" "$out/checks"
printf '%s:%s\n' "$src/after" "$(cat "$src/classpath")" > "$out/classpath"
here=$(cd "$(dirname "$0")" && pwd)
bash "$here/../run.sh" "$out" after tests 2>&1 | tee "$out/log"
python3 -B "$here/check_qualifiers.py" --log "$out/log" --results "$(dirname "$out")/results.csv"
