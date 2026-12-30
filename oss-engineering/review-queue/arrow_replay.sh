#!/usr/bin/env bash
# Replay the eight selected Arrow contributions on a single disposable checkout.
set -euo pipefail
if [[ $# != 2 && $# != 3 ]] || [[ $# == 3 && $3 != --prepare-only ]]; then
    echo "Usage: bash $0 ARROW_REPO NEW_DIR [--prepare-only]" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd -P)
source_repo=$(cd "$1" && pwd -P)
pin=709214ce90abf4ac21c22e593b3a01e8f7be97d7
git -C "$source_repo" cat-file -e "$pin^{commit}"
dest=$(realpath -m -- "$2")
case "$dest/" in "$source_repo/"*) echo 'Use a new folder outside the source tree' >&2; exit 2 ;; esac
mkdir -- "$dest"
cd "$dest"
git clone --quiet --local --no-checkout -- "$source_repo" src
git -C src checkout --quiet --detach "$pin"
for name in testing parquet-testing; do
    revision=$(git -C src rev-parse "HEAD:$name")
    if [[ -e "$source_repo/$name/.git" ]] &&
            git -C "$source_repo/$name" cat-file -e "$revision^{commit}" 2>/dev/null; then
        git clone --quiet --local --no-checkout -- "$source_repo/$name" "src/$name"
        git -C "src/$name" checkout --quiet --detach "$revision"
    else
        git -C src submodule update --init -- "$name"
    fi
done
for rank in 1 11 17 18 19 20 21 22; do
    python3 -B "$here/pick.py" --source "$dest/src" --case "$rank" --export "case-$rank"
done
for patch in "$dest"/case-*/*/*.diff; do
    git -C src apply --whitespace=error "$patch"
done
cd src
git diff --check
python3 -B "$here/arrow_checks.py" --tree . --tree-only
if [[ ${3:-} == --prepare-only ]]; then exit 0; fi

export CARGO_TARGET_DIR="$dest/target" CARGO_INCREMENTAL=0
export RUST_TEST_THREADS=${RUST_TEST_THREADS:-2} CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export PYO3_PYTHON=${PYO3_PYTHON:-$(python3 -c 'import sys;print(sys.executable)')}
libdir=$("$PYO3_PYTHON" -c 'import sys, sysconfig
from pathlib import Path
paths = [Path(sys.base_prefix) / "lib", Path(sysconfig.get_config_var("LIBDIR") or "/usr/lib")]
print(":".join(str(p) for p in dict.fromkeys(paths) if p.is_dir()))')
[[ -n $libdir ]] || { echo 'Python development library directory missing' >&2; exit 1; }
export LIBRARY_PATH="$libdir${LIBRARY_PATH:+:$LIBRARY_PATH}"
export LD_LIBRARY_PATH="$libdir${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
"$PYO3_PYTHON" -c 'import pyarrow,sys; print(sys.version, pyarrow.__version__)'
rustc -Vv
cargo fmt --all -- --check
typos --config typos.toml
cargo test --locked --workspace --no-fail-fast > "$dest/cargo.log" 2>&1 ||
    { tail -60 "$dest/cargo.log"; exit 1; }
python3 -B "$here/arrow_checks.py" --tree . --capture "$dest/cargo.log" --out "$dest/results"
cargo clippy --locked --workspace --all-targets --all-features -- -D warnings
python3 -B "$here/arrow_checks.py" --compare "$dest/results/arrow-tests.json.gz"
example=parquet/examples/arrow_pipeline.rs
test ! -e "$example"
cp "$here/arrow_pipeline.rs" "$example"
trap 'rm -- "$example"' EXIT
cargo build --locked --workspace --example arrow_pipeline
"$CARGO_TARGET_DIR/debug/examples/arrow_pipeline" | tee "$dest/arrow-pipeline.log"
cmp "$here/arrow-pipeline.log" "$dest/arrow-pipeline.log"
