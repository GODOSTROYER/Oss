#!/usr/bin/env bash
# Create throwaway example targets without touching either checkout.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
pin=bfa35448832c3a2abc28e0b7d4ade4a26caee4e7
base=${1:?supply clean checkout, patched checkout, then a new output directory}
after=${2:?supply patched checkout}
out=${3:?supply a new output directory}
for tree in "$base" "$after"; do
    test "$(git -C "$tree" rev-parse HEAD)" = "$pin" || { echo "Unexpected revision of $tree" >&2; exit 1; }
done
git -C "$base" diff --exit-code HEAD --
git -C "$after" diff --check HEAD --
mkdir "$out"
git -C "$after" diff HEAD -- kernel/src/incremental_scan/mod.rs kernel/src/log_replay/mod.rs \
    kernel/tests/incremental_scan.rs > "$out/candidate.diff"
for side in base after; do
    dest="$out/$side"
    mkdir "$dest"
    git -C "$base" archive "$pin" | tar -x -C "$dest"
    if [[ $side == after ]]; then
        # Use patch in the disposable tree, even inside an enclosing Git workspace.
        patch -d "$dest" -p1 --batch --fuzz=0 < "$out/candidate.diff"
    fi
    cp "$here/probe.rs" "$dest/kernel/heap_3235.rs"
    cat >> "$dest/kernel/Cargo.toml" <<'TOML'

[[example]]
name = "heap_3235"
path = "heap_3235.rs"
TOML
done
for file in kernel/src/{incremental_scan,log_replay}/mod.rs kernel/tests/incremental_scan.rs; do
    cmp "$base/$file" "$out/base/$file"
    cmp "$after/$file" "$out/after/$file"
done
if cmp -s "$out/base/kernel/src/incremental_scan/mod.rs" "$out/after/kernel/src/incremental_scan/mod.rs"; then
    echo 'Missing incremental scan change' >&2
    exit 1
fi
