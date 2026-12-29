#!/usr/bin/env bash
# Fresh process per workload keeps the previous engine out of the counters.
set -euo pipefail
bin=${1:?supply the probe binary}
tables=${2:?supply the generated table directory}
"$bin" append "$tables/append"
"$bin" pruned "$tables/append"
"$bin" mixed_pruned "$tables/mixed"
"$bin" dv "$tables/dv"
"$bin" retag "$tables/retag"
