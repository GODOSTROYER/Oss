#!/usr/bin/env bash
# Compare one benchmark file. No upstream branch or checkout is changed.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "${1:?usage: compare-2809.sh BALLISTA_CHECKOUT}" && pwd)
scratch=$(mktemp -d)
trap 'rm --recursive -- "$scratch"' EXIT
cd "$scratch"
file=benchmarks/src/bin/shuffle_bench.rs
base=a882d9d8a2642dde6a499b0ad3a9992ca71a228e
draft=fbdf49500eaeb83640dd8b824b6dc1c2644cfe4c
main=076d1a883d7378e7f8358a8e326625ba4635d1be
for revision in "$base" "$draft" "$main"; do
    git -C "$repo" show "$revision:$file" > "$revision.rs"
    printf '%s blob=%s\n' "$revision" "$(git hash-object "$revision.rs")"
done

# First transplant the draft's benchmark edits onto the selected main.
git merge-file -p "$main.rs" "$base.rs" "$draft.rs" > on-main.rs
echo "draft on main conflicts=0"
mkdir -p "$(dirname "$file")"
cp "$main.rs" "$file"
git apply --whitespace=error --include="$file" "$here/../change.diff"
printf 'rank 15 blob=%s\n' "$(git hash-object "$file")"
rc=0
git merge-file -p "$file" "$main.rs" on-main.rs > combined.rs || rc=$?
echo "rank 15 with draft on main conflicts=$rc"
[[ "$rc" == 4 && "$(grep -c '^<<<<<<< ' combined.rs)" == 4 ]]
