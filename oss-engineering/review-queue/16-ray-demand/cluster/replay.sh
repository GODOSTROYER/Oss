#!/usr/bin/env bash
# Run under the matching virtualenv from ../../RAY.md.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
base=$(cd "${1:?usage: replay.sh RAY_SOURCE [recorded|fresh]}" && pwd)
mode=${2:-recorded}
[[ "$mode" == recorded || "$mode" == fresh ]] || exit 2
(cd "$base" && sha256sum --check "$here/sources.sha256" >&2)

work=$(mktemp -d "${TMPDIR:-/tmp}/rXXX")
trap 'rm -rf -- "$work"' EXIT
unset RAY_ADDRESS PYTHONPATH
export HOME="$work/home" TMPDIR="$work" RAY_TMPDIR="$work"
export RAY_USAGE_STATS_ENABLED=0 RAY_ENABLE_WINDOWS_OR_OSX_CLUSTER=0
export RAY_num_server_call_thread=1 RAY_num_grpc_internal_threads=1
export RAY_worker_num_grpc_internal_threads=1 RAY_max_pending_lease_requests_per_scheduling_category=10
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export PYTHONPYCACHEPREFIX="$work/cache"
mkdir "$HOME" "$work/candidate"
while read -r digest file; do
    mkdir -p "$work/candidate/$(dirname "$file")"
    cp "$base/$file" "$work/candidate/$file"
done < "$here/sources.sha256"
(
    cd "$work/candidate"
    git apply --whitespace=error "$here/../change.diff" "$here/../../23-ray-groups/change.diff"
)

snapshot="$here/trace.json.gz"
if [[ "$mode" == fresh ]]; then
    python "$here/capture.py" "$work" >&2
    gzip -dc "$snapshot" | cmp - "$work/trace.json"
    snapshot="$work/raw"
fi

for rank in 16 23; do
    for side in base candidate; do
        root="$base"
        if [[ "$side" == candidate ]]; then root="$work/candidate"; fi
        python "$here/../../ray_run.py" "$rank" "$root" \
            --probe "$here/probe.py" "$rank" "$snapshot" \
            > "$work/$side.out" 2> "$work/$side.modules" || {
                cat "$work/$side.modules" >&2
                exit 1
            }
        cat "$work/$side.modules"
    done
    paste "$work/base.out" "$work/candidate.out" | awk '
        NF != 16 { exit 1 }
        { for (i=1; i<=7; ++i) if ($i != $(i+8)) exit 1 }
        NR == 1 {
            print "phase    tasks groups cap launches unmet failed  " $8 "_base  " $8 "_patched"
            next
        }
        {
            printf "%-8s %5d %6d %3d %8d %5d %6s %10d %13d\n", $1,$2,$3,$4,$5,$6,$7,$8,$16
            if ($1 == "mixed" && $4 == 64 && $16 < $8) improved=1
        }
        END { if (NR != 19 || !improved) exit 1 }'
done
