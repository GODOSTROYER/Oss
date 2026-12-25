# arrow-rs-parquet-dict: harness for apache/arrow-rs #11303 and #10694

Tree under test: `7b381758240021becd5c37aa543eca807419b77a` (parquet 60.3.0), rustc 1.100.1, `--release`,
features `arrow,snap,zstd,simdutf8`, glibc malloc behind a counting wrapper. Linux x86_64, 4 shared vCPU (load ~15).

    R=/home/user/upstream/apache__arrow-rs; O=$R/target/dict-harness
    git -C $R worktree add --detach .worktree-proto HEAD
    git -C $R/.worktree-proto apply $PWD/prototype.patch
    ./build.sh $R main; ./build.sh $R/.worktree-proto proto     # -> $O/{main,proto}/harness
    ./gen.sh $O/main/harness $O/data                            # string files, arrow-rs writer
    PY=/home/user/venvs/arrow-rs-parquet-dict/bin/python        # pyarrow 27.0.0
    $PY gen_large.py $O/data                                    # #10694 shape, pyarrow writer
    ./measure.sh $O          > results-sparse.txt
    ./measure-large.sh $O $PY > results-large.txt
    ./icount.sh $O           > results-icount.txt               # callgrind, deterministic
    ./adverse.sh $O          > results-adverse.txt              # interleaved repeats of the unfavourable cases
    $PY -I summarize_adverse.py results-adverse.txt > results-adverse-summary.txt

`prototype.patch` is an EXPERIMENT, not a proposed change. `PDICT=eager|nocopy|lazy|adaptive|hybrid`
picks the variant. `hybrid` was added last: results-sparse, -large, -criterion and -tests predate it, so
**no unit or integration test has been run with `hybrid`**. Its rows in results-icount.txt were appended by hand
(same method, fewer iterations).

| file | content |
|---|---|
| results-sparse.txt | selectivity x value size x codec, main vs. variants |
| results-large.txt | #10694 shape, with a parquet-cpp baseline |
| results-allocator.txt | same with `MALLOC_MMAP_MAX_=0 MALLOC_TRIM_THRESHOLD_=4000000000` |
| results-profile.txt | `perf record -e cpu-clock -F 4000 -g`, exclusive and inclusive shares |
| results-criterion.txt | project's own `arrow_reader` bench, main vs. prototype, with a null control |
| results-icount.txt | instructions per read |
| results-adverse*.txt | interleaved repeats, 7 runs per variant; shows the real regressions of `adaptive` and `hybrid` |
| results-tests.txt | parquet tests with the prototype; the 4 failures at the top are the missing `testing` submodule, rerun below them |

Criterion binaries: `cargo bench -p parquet --bench arrow_reader --features arrow,test_common,experimental --no-run`
in $R without and with the patch, copied to $O/bench-main and $O/bench-proto, then run with
`PDICT=... bench-X --bench 'arrow_array_reader/(StringArray|BinaryArray)/dictionary encoded'`.
Profiles: `perf record -e cpu-clock -F 4000 -g`, then `perf report --children`. Symbols are v0-mangled.

Wall and CPU times are indicative only. Trust alloc/peak/minflt/instruction counts first.
Caveat: totals for `s12_1k_none all` include up to ~10% of heap-layout dependent `realloc` copies; the
8.7% lower count for `adaptive` there is that artefact, not a gain (gather-loop instructions are equal).
