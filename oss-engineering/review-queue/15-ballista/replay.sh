#!/usr/bin/env bash
# Run the nine distinct cases shared by the README and review matrices.
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: bash replay.sh [--dry-run] SHUFFLE_BENCH NEW_LOG_DIR [FIXTURE_DIR]
Supply an executable path and an empty or new log directory. The default
fixture directory is NEW_LOG_DIR/keys. A new fixture requires PyArrow.
CASE defaults to this script's directory and contains fixtures.py and check.py.
PYTHON defaults to python3. TIMEOUT_SECONDS defaults to 120 per command.
--dry-run prints commands without running them or writing files.
EOF
}
die() { printf '%s\n' "$*" >&2; exit 2; }

dry=0
case ${1:-} in
    --help|-h) usage; exit 0 ;;
    --dry-run) dry=1; shift ;;
esac
[[ $# -eq 2 || $# -eq 3 ]] || { usage >&2; exit 2; }
[[ -n $1 && $1 != -* && -n $2 && -n ${3-keys} ]] || die "Invalid path or option"
bench=$1
[[ $bench == */* ]] || bench=./$bench
logs=$2
data=${3:-"$logs/keys"}
[[ ! -e $logs || -d $logs ]] || die "Expected a log directory: $logs"
[[ ! -e $data || -d $data ]] || die "Expected a fixture directory: $data"
[[ $logs != "$data" && ! $logs -ef $data ]] || die "Keep logs and fixture files separate"
tools=${CASE:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)}
python=${PYTHON:-python3}
seconds=${TIMEOUT_SECONDS:-120}
[[ $seconds =~ ^[1-9][0-9]*$ ]] || die "TIMEOUT_SECONDS must be a positive integer"
timer=timeout
command -v timeout >/dev/null || timer=gtimeout
shopt -s nullglob dotglob
contents=("$logs"/*)
(( ${#contents[@]} == 0 )) || die "Log directory must be empty: $logs"
files=("$data"/*)
if (( ${#files[@]} )); then
    (( ${#files[@]} == 4 )) || die "Expected only four fixture files in $data"
    for part in "$data"/part-{0..3}.parquet; do
        [[ -f $part && -s $part ]] || die "Missing or empty fixture file: $part"
    done
fi
if (( ! dry )); then
    [[ -x $bench && -f $bench ]] || die "Missing executable: $bench"
    [[ -f $tools/check.py ]] || die "Set CASE to the directory containing check.py"
    (( ${#files[@]} )) || [[ -f $tools/fixtures.py ]] || die "Missing $tools/fixtures.py"
    command -v "$timer" >/dev/null || die "Install GNU timeout or gtimeout"
    command -v "$python" >/dev/null || die "Missing Python: $python"
    mkdir -p -- "$logs"
fi

capture() {
    local name=$1 status=0 line
    shift
    local -a cmd=("$timer" -k 5 "$seconds" "$@")
    printf -v line '%q ' "${cmd[@]}"
    printf -v line '%s> %q 2> %q' "$line" "$logs/$name" "$logs/$name.err"
    if (( dry )); then printf '%s\n' "$line"; return; fi
    printf '%s\n' "$line" >> "$logs/commands.txt"
    "${cmd[@]}" > "$logs/$name" 2> "$logs/$name.err" || status=$?
    printf '%s\t%d\n' "$name" "$status" >> "$logs/status.tsv"
    if (( status )); then
        printf '%s failed (%d). See %s\n' "$name" "$status" "$logs/$name.err" >&2
        exit "$status"
    fi
}

if (( ! ${#files[@]} )); then
    capture fixture.log "$python" -B "$tools/fixtures.py" "$data"
fi
common=(--input "$data" --partitions 16 --batch-size 8192 --vcores 1 --iterations 1)
# Exercise the default sort writer and the default queue capacity of 2.
capture sort.log "$bench" "${common[@]}" --output-dir "$logs/sort-files"
runs=("$logs/sort.log")
pipeline() {
    local name=$1 inputs=$2 column=$3
    shift 3
    capture "$name.log" "$bench" "${common[@]}" --writer pipelined --partition-stats \
        --inputs "$inputs" --hash-columns "$column" "$@"
    runs+=("$logs/$name.log")
}
pipeline single        1 0
pipeline uniform       4 0
pipeline uniform-slow  4 0 --queue-capacity 1 --consumer-delay-ms 2
pipeline skew          4 1 --queue-capacity 1
pipeline skew-slow     4 1 --queue-capacity 1 --consumer-delay-ms 2
pipeline skew-wide     4 1 --queue-capacity 8 --consumer-delay-ms 2
pipeline constant-slow 4 2 --queue-capacity 1 --consumer-delay-ms 2
# Output 0 gets 16 full batches and 7 remaining rows. The other 15 stay empty.
pipeline tail          4 2 --queue-capacity 1 --limit 131079
capture checked.json "$python" -B "$tools/check.py" --matrix all \
    --require-partition-stats "${runs[@]}"
if (( ! dry )); then printf 'Validated both matrices. See %s/checked.json\n' "$logs"; fi
