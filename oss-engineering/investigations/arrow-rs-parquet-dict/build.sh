#!/usr/bin/env bash
# usage: build.sh <arrow-rs tree> <label>   -> $OUT/<label>/harness
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
tree=$(realpath "$1"); label=$2
OUT=${OUT:-/home/user/upstream/apache__arrow-rs/target/dict-harness}
b=$OUT/$label; mkdir -p "$b/src"
sed "s#@UPSTREAM@#$tree#" "$here/harness/Cargo.toml.in" > "$b/Cargo.toml"
cp "$here/harness/src/main.rs" "$b/src/main.rs"
export RUSTUP_TOOLCHAIN=${RUSTUP_TOOLCHAIN:-1.100.1} CARGO_BUILD_JOBS=2 CARGO_TARGET_DIR=$b/target
export RUSTFLAGS="-C force-frame-pointers=yes"
cargo build --release --manifest-path "$b/Cargo.toml"
cp "$b/target/release/dict-harness" "$b/harness"
