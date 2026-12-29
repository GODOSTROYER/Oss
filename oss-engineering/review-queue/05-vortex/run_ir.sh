#!/usr/bin/env bash
# Run after the standalone Vortex crates have been prepared.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
out=$(cd "${1:?give the main replay output directory}" && pwd)
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_BUILD_JOBS=1
export CARGO_PROFILE_RELEASE_OPT_LEVEL=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=32
groups=(main ratios)
checker=check_ir.py
dest="$out/ir"
if [[ ${2:-} == alp ]]; then
  groups=(alp)
  checker=alp_ir.py
  dest="$out/alp-ir"
fi
mkdir "$dest"
cc -O2 -c "$case_dir/counter.c" -o "$dest/counter.o"
for group in "${groups[@]}"; do
  for side in base after; do
    (
      cd "$out/$side-run/probe"
      export CARGO_TARGET_DIR="$PWD/target"
      mkdir -p examples
      cmp "$case_dir/probe.rs" probe.rs
      name=ir_vortex_$group
      case "$group" in
        main) python3 -B "$case_dir/ir_probe.py" probe.rs > "examples/$name.rs" ;;
        ratios)
          python3 -B "$case_dir/ratios.py" timing probe.rs > "$dest/$side-ratios.rs"
          python3 -B "$case_dir/ir_probe.py" "$dest/$side-ratios.rs" > "examples/$name.rs" ;;
        alp) python3 -B "$case_dir/alp_ir.py" prepare probe.rs > "examples/$name.rs" ;;
      esac
      cargo rustc --release --offline --frozen --example "$name" -- -C "link-arg=$dest/counter.o"
    )
  done
  for run in base-1 after-1 after-2 base-2; do
    bin="$out/${run%-*}-run/probe/target/release/examples/ir_vortex_$group"
    dir="$dest/$group-$run"
    mkdir "$dir"
    sha256sum "$bin" > "$dir/binary.sha256"
    if [[ $group == alp ]]; then export V05_SIDE="${run%-*}"; fi
    taskset -c "${IR_CPU:-1}" valgrind --tool=callgrind --collect-atstart=no \
      --callgrind-out-file="$dir/count" --log-file="$dir/log" "$bin" > "$dir/labels"
    sha256sum --check "$dir/binary.sha256"
  done
done
python3 -B "$case_dir/$checker" "$dest" > "$dest/counts.csv"
