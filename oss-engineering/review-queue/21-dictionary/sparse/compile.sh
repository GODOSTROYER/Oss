#!/usr/bin/env bash
# Direct build with an existing Arrow Rust release dependency directory.
# Usage: bash compile.sh DEPS ARROW_TREE NEW_OUTPUT
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
deps=$(realpath "$1")
source_dir=$(realpath "$2")/arrow-string/src
mkdir "$3"
cd "$3"
export TMPDIR="$PWD" RUSTUP_NO_UPDATE_CHECK=1
cp "$here"/{lib.rs,sparse.rs} .
for module in like predicate binary_like binary_predicate; do
    cp "$source_dir/$module.rs" .
done
common=(--edition=2024 -C opt-level=2 -C codegen-units=64 -C debuginfo=0 -D warnings -L "dependency=$deps")
for dep in arrow_schema arrow_array arrow_buffer arrow_data arrow_select regex regex_syntax memchr rand; do
    matches=("$deps"/lib"$dep"-*.rlib)
    if [[ ${#matches[@]} != 1 || ! -f ${matches[0]} ]]; then
        echo "Need one compiled library for $dep" >&2
        exit 1
    fi
    common+=(--extern "$dep=${matches[0]}")
done
inputs() {
    for module in like predicate binary_like binary_predicate; do
        cmp "$source_dir/$module.rs" "$module.rs"
    done
    cmp "$here/sparse.rs" sparse.rs
    cmp "$here/lib.rs" lib.rs
    sha256sum *.rs
    (cd "$deps"; sha256sum lib*.rlib lib*.so)
}
rustc --version
inputs > before.sha256
rustc "${common[@]}" --crate-name subject --crate-type rlib lib.rs -o libsubject.rlib
rustc "${common[@]}" --extern arrow_string=libsubject.rlib sparse.rs -o sparse
sha256sum libsubject.rlib sparse
./sparse | tee results.log
inputs > after.sha256
cmp before.sha256 after.sha256
echo 'PASS module, probe and dependency fingerprints checked before and after'
