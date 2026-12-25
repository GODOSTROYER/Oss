export RUSTUP_HOME=/tmp/claude-0/s/710034618274/scratchpad/review-correctness/rustup CARGO_BUILD_JOBS=2 CARGO_TARGET_DIR=/tmp/claude-0/s/710034618274/scratchpad/review-correctness/miri-target XDG_CACHE_HOME=/tmp/claude-0/s/710034618274/scratchpad/review-correctness/xdg MIRIFLAGS="-Zmiri-disable-isolation -Zmiri-no-extra-rounding-error"
cd /home/user/upstream/arrow-rs-wt/review-correctness
cargo +nightly miri setup; cargo +nightly miri test -p arrow-ord --features "" --lib test_sort_sliced_list
cargo +nightly miri setup --target i686-unknown-linux-gnu; cargo +nightly miri test --target i686-unknown-linux-gnu -p arrow-ord --lib test_sort_sliced_list
