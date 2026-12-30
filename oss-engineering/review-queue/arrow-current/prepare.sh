#!/usr/bin/env bash
# Make separate, disposable local benchmark and candidate commits for rank 1.
set -euo pipefail
oss="$(realpath "${1:?oss-engineering directory}")"
source_tree="$(realpath "${2:?Arrow Git checkout containing 709214c}")"
work="$(realpath -m "${3:?new work directory}")"
patches="$oss/implementation/arrow-rs-sort-sliced/list-only"
pin=709214ce90abf4ac21c22e593b3a01e8f7be97d7
mkdir "$work"
cd "$work"
(
    cd "$patches"
    sha256sum -c - <<'HASHES'
79cc75dbdba78da005a44c663cfcf02df4d8eabb548f5031d0c8ec947b06db0c  0001-bench.diff
eef6dd662016ed83544a77d5d88781cb4f735eaf21fda6606c8ce6e56b507220  0002-fix.diff
HASHES
)
git clone -q --local --no-hardlinks --no-checkout "$source_tree" base
git -C base remote remove origin
git -C base switch -q --detach "$pin"
test "$(git -C base rev-parse 'HEAD^{tree}')" = 7ca6e079f125c5319471c21fee15ba7a21a18840
export GIT_AUTHOR_NAME="Local validation" GIT_COMMITTER_NAME="Local validation"
export GIT_AUTHOR_EMAIL="local@example.invalid" GIT_COMMITTER_EMAIL="local@example.invalid"
commit_patch() {
    local side="$1" patch="$2" stamp="$3" want="$4" subject="$5"
    git -C "$side" apply --index "$patches/$patch"
    git -C "$side" diff --cached --check
    GIT_AUTHOR_DATE="$stamp +0000" GIT_COMMITTER_DATE="$stamp +0000" \
        git -C "$side" commit -q --no-gpg-sign -m "$subject"
    test "$(git -C "$side" rev-parse 'HEAD^{tree}')" = "$want"
    git -C "$side" log -1 --format='%H  %T  %s'
}
commit_patch base 0001-bench.diff 1798600823 de21e4365008ba7785c8e02265d87490acf6c05c \
    "bench(arrow): measure sorting sliced and compact lists"
git -C base worktree add -q --detach "$work/cand" HEAD
commit_patch cand 0002-fix.diff 1798600824 2d1a90c2c016fff1219f0f6df032c8c36536802e \
    "perf(arrow-ord): restrict child ranking to the offsets of a sliced list"
test "$(git -C cand rev-parse HEAD~2)" = "$pin"
for side in base cand; do
    test -z "$(git -C "$side" status --porcelain)"
    (cd "$side" && sha256sum Cargo.lock arrow/benches/sort_kernel.rs arrow-ord/src/sort.rs)
done
