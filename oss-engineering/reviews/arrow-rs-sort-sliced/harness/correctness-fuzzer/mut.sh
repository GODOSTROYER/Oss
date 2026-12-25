S=/tmp/claude-0/s/710034618274/scratchpad/review-correctness; W=/home/user/upstream/arrow-rs-wt/review-correctness
export CARGO_BUILD_JOBS=2; F=$W/arrow-ord/src/sort.rs
m() { git -C $W checkout -q -- arrow-ord/src/sort.rs; python3 -I - "$F" "$1" <<'P'
import sys
f,m=sys.argv[1:]; s=open(f).read()
def r(a,b):
    global s; assert s.count(a)==1,(m,s.count(a)); s=s.replace(a,b)
if m=="A_skip_null_rows":
    r("for (offset, size) in offsets.iter().zip(sizes.iter()) {\n        let (start, size) = (offset.as_usize(), size.as_usize());","for &index in &value_indices {\n        let (start, size) = (offsets[index as usize].as_usize(), sizes[index as usize].as_usize());")
if m=="B_view_child_shifted": r("    let first = first.min(last);\n    let rank = child_rank(&array.values().slice(first, last - first), options)?;","    let first = first.min(last);\n    let back = first.min(1);\n    let rank = child_rank(&array.values().slice(first - back, last - first), options)?;")
if m=="C_no_empty_guard": r("            if size == 0 {\n                return (index, &[][..]);\n            }\n","")
if m=="D_range_includes_empty": r("        if size != 0 {\n            first","        if true {\n            first")
if m=="E_list_child_shifted": r("let last = offsets[array.len()].as_usize();\n    let rank = child_rank(&array.values().slice(first, last - first), options)?;","let last = offsets[array.len()].as_usize();\n    let back = first.min(1);\n    let rank = child_rank(&array.values().slice(first - back, last - first), options)?;")
open(f,"w").write(s)
P
}
for x in NONE A_skip_null_rows B_view_child_shifted C_no_empty_guard D_range_includes_empty E_list_child_shifted; do
 m $x; echo "## $x: $(git -C $W diff --stat | tail -1)"
 (cd $S/fix && cargo build --release 2>&1 | grep -E "^error|Finished"; target/release/difft count 40000 | cut -c1-230)
 [ $x = A_skip_null_rows ] && { $S/fix/target/release/difft run 400000 $S/A.bin | head -1 2>/dev/null; cmp $S/A.bin $S/base.bin && echo A identical to base; $S/fix/target/release/difft unchecked 200000 | awk '{print $2,$3}' | sort | uniq -c; }
 (cd $W && CARGO_TARGET_DIR=$S/test-target cargo test -p arrow-ord --lib $([ $x = NONE ] || echo sort::) 2>&1 | grep -E "^error|FAILED|test result")
done
git -C $W checkout -q -- arrow-ord/src/sort.rs; git -C $W status --short; echo DONE
