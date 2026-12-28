#!/usr/bin/env bash
# Prepare an isolated probe crate. Usage: bash prepare.sh CHECKOUT NEW_DIR
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
archive="$here/../../investigations/tokenizers-2927/heapattr"
src=$(cd "$1/tokenizers" && pwd)
test -f "$src/Cargo.toml"
mkdir "$2"
mkdir "$2/src"
sed "s|path = \"@SRC@\"|path = \"$src\", default-features = false, features = [\"parallelism\", \"serialize\", \"bpe\", \"convert\"]|" \
    "$archive/Cargo.toml" > "$2/Cargo.toml"
# Keep the archived allocator and one-symbol BPE fixture. Supply a new driver.
sed -e '/^\/\/!/d' -e '/^fn rss()/,$d' "$archive/src/main.rs" > "$2/src/heap.rs"
grep '^const TINY:' "$archive/src/main.rs" >> "$2/src/heap.rs"
cp "$here/probe.rs" "$2/src/main.rs"
