#!/usr/bin/env bash
# Native controls for the part-0.parquet produced by fixtures.py on x86-64.
set -euo pipefail
fail() { printf '%s\n' "$*" >&2; exit 1; }
[[ $# == 3 ]] || { echo 'Usage: bash errors.sh SHUFFLE_BENCH PART_0_PARQUET NEW_LOG_DIR' >&2; exit 2; }
bench=$1
input=$2
out=$3
python=${PYTHON:-python3}
seconds=${TIMEOUT_SECONDS:-120}
timer=timeout
command -v timeout >/dev/null || timer=gtimeout
command -v "$timer" >/dev/null || fail 'Install GNU timeout or gtimeout.'
command -v "$python" >/dev/null || fail 'Set PYTHON to an interpreter with PyArrow.'
[[ $seconds =~ ^[1-9][0-9]*$ ]] || fail 'TIMEOUT_SECONDS must be a positive integer.'
[[ $bench == */* ]] || bench=./$bench
[[ -f $bench && -x $bench && -s $input && -f $input && -n $out && ! -e $out ]] ||
    fail 'Check binary, fixture and new log directory.'
export NO_COLOR=1 RUST_BACKTRACE=0
mkdir -- "$out"
capture() {
    local name=$1
    shift
    status=0
    "$timer" -k 5 "$seconds" "$bench" "$@" >"$out/$name.out" 2>"$out/$name.err" || status=$?
    printf '%s\t%s\n' "$name" "$status" >>"$out/status.tsv"
}
reject() {
    local name=$1 message=$2
    shift 2
    capture "$name" --input "$input" "$@"
    [[ $status == 2 ]] && grep -Fq -- "$message" "$out/$name.err" &&
        ! grep -Fq '=== Results ===' "$out/$name.out" ||
        fail "Expected the specific CLI error for $name. See $out/$name.err"
}
sort_queue='error: --queue-capacity and --consumer-delay-ms require --writer pipelined'
stats='error: --partition-stats requires --writer pipelined and --vcores 1'
reject queue-zero "error: invalid value '0' for '--queue-capacity" --writer pipelined --queue-capacity 0
reject input-zero "error: invalid value '0' for '--inputs" --inputs 0
reject sort-delay "$sort_queue" --consumer-delay-ms 1
reject sort-queue "$sort_queue" --queue-capacity 1
reject sort-stats "$stats" --partition-stats
reject multi-stats "$stats" --writer pipelined --partition-stats --vcores 2
reject bad-key 'error: --hash-columns index 4 is outside the input schema' --writer pipelined --hash-columns 4

# Only the private copy is modified. Its first page for the hash column starts
# with a Thrift STOP field, so page type is missing but the footer still parses.
"$python" -B - "$input" "$out/bad-page.parquet" <<'PY'
from pathlib import Path
import sys
import pyarrow.parquet as pq

src, dst = map(Path, sys.argv[1:])
footer = pq.read_metadata(src)
if footer.num_rows != 131072 or footer.num_columns != 4 or footer.num_row_groups != 16:
    raise ValueError("Expected one complete file from fixtures.py")
# Reading a constant column can use the footer statistics without decoding
# the damaged page. Make the failure depend on the varying skew key.
column = footer.row_group(0).column(1)
if not column.statistics or column.statistics.min == column.statistics.max:
    raise ValueError("Expected a varying column for the damaged-page check")
offset = column.data_page_offset
if column.path_in_schema != "skew_key" or not 4 <= offset < src.stat().st_size - footer.serialized_size - 8:
    raise ValueError("Expected a readable skew_key data page")
with dst.open("xb") as f:
    f.write(src.read_bytes())
    f.seek(offset)
    f.write(b"\0")
if pq.read_metadata(dst).num_rows != footer.num_rows:
    raise ValueError("Corruption reached the footer")
PY

mkdir -- "$out/sort"
mkdir -- "$out/sort/task_0"
marker="$out/sort/marker"
nested="$out/sort/task_0/marker"
printf 'keep me\n' > "$marker"
printf 'keep child\n' > "$nested"
check_marker() {
    printf 'keep me\n' | cmp -s - "$marker" || fail "Marker changed during $1"
    printf 'keep child\n' | cmp -s - "$nested" || fail "Task marker changed during $1"
}
common=(--partitions 4 --batch-size 8192 --output-dir "$out/sort")
for mode in sort pipelined; do
    capture "$mode-ok" --input "$input" --hash-columns 2 --writer "$mode" "${common[@]}"
    log="$out/$mode-ok.out"
    [[ $status == 0 ]] && grep -Fxq '=== Results ===' "$log" &&
        grep -Eq '^Total rows:[[:space:]]+131072$' "$log" &&
        grep -Eq '^[[:space:]]+output_rows: 131072$' "$log" ||
        fail "Expected a successful single-file control in $mode. See $out/$mode-ok.err"
    check_marker "$mode-ok"
    if [[ $mode == pipelined ]]; then
        # No --partition-stats. Only the two output-zero counters should appear.
        grep -Eq '^Writer:[[:space:]]+Pipelined$' "$log" &&
            grep -Eq '^[[:space:]]+active_inputs: 1$' "$log" &&
            grep -Eq '^[[:space:]]+output_0_rows: 131072$' "$log" &&
            grep -Eq '^[[:space:]]+output_0_batches: 16$' "$log" &&
            [[ $(grep -Ec '^[[:space:]]*output_[0-9]+_' "$log") == 2 ]] ||
            fail "Unexpected default pipelined metrics in $log"
    else
        grep -Eq '^Writer:[[:space:]]+Sort$' "$log" &&
            ! grep -Eq '^[[:space:]]*(output_[0-9]+_|active_inputs:|Queue capacity:|Output 0 delay:)' "$log" ||
            fail "Unexpected sort metrics in $log"
    fi

    capture "$mode-bad" --input "$out/bad-page.parquet" --hash-columns 1 --writer "$mode" "${common[@]}"
    log="$out/$mode-bad.out"
    err="$out/$mode-bad.err"
    # The debug binary currently calls expect("shuffle write failed") on Err.
    [[ $status == 101 ]] && grep -Eq '^Total rows:[[:space:]]+131072$' "$log" &&
        grep -Fq 'shuffle write failed' "$err" &&
        grep -Eq 'Required field (r#type|type_?) is missing' "$err" &&
        ! grep -Fq '=== Results ===' "$log" ||
        fail "Expected a missing Parquet page type in $mode. See $err"
    check_marker "$mode-bad"
done
printf 'Validated seven CLI errors, two single-file reads, default metrics, two damaged-page failures and root and task marker preservation in %s\n' "$out"
