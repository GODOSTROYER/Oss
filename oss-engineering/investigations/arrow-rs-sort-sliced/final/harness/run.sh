#!/bin/sh
# Builds both sides and measures them. See build.sh and measure.sh.
#
# usage: run.sh <baseline worktree> <candidate worktree> <new build dir> <output dir> [rounds]
set -eu
here=$(cd "$(dirname "$0")" && pwd)
sh "$here/build.sh" "${1:?baseline worktree}" "${2:?candidate worktree}" "${3:?build dir}"
sh "$here/measure.sh" "$3" "${4:?output dir}" "${5:-6}"
