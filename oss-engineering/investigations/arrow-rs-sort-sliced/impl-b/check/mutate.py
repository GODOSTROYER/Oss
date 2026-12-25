# Copy the good sort.rs to /tmp/sort.good.rs first; the script restores it at the end.
import subprocess,shutil,os
G='/tmp/sort.good.rs'; P='/home/user/upstream/arrow-rs-wt/impl-b/arrow-ord/src/sort.rs'
src=open(G).read()
M=[("List: offsets not rebased","as_usize() - first;","as_usize();"),
("List: span starts at 0 (slower only, EXPECTED to pass)","let first = offsets[0].as_usize();","let first = 0;"),
("List: span ends one early","array.values().slice(first, last - first);\n    let rank","array.values().slice(first, last - first - 1);\n    let rank"),
("List: end offset not rebased","offsets[index as usize + 1].as_usize() - first","offsets[index as usize + 1].as_usize()"),
("ListView: index not rebased","&rank[r.start - first..r.end - first]","&rank[r]"),
("ListView: index off by one","&rank[r.start - first..r.end - first]","&rank[r.start - first + 1..r.end - first + 1]"),
("ListView: first from the last row","first = first.min(r.start);","first = r.start;"),
("ListView: last from the last row","last = last.max(r.end);","last = r.end;"),
("ListView: empty rows not special-cased","true => &[],","true => &rank[r.start - first..r.end - first],"),
("ListView: mask not rebased","unused.set_bit(i - first, false);","unused.set_bit(i.min(values.len() - 1), false);"),
("ListView: mask misses the first value of a row","for i in ranges().flatten()","for i in ranges().flat_map(|r| r.skip(1))"),
("ListView: never masks (slower only, EXPECTED to pass)","used < values.len() / 2","false"),
]
try:
  for n,a,b in M:
    assert src.count(a)>=1,(n,src.count(a))
    open(P,'w').write(src.replace(a,b))
    r=subprocess.run("CARGO_BUILD_JOBS=2 cargo test -p arrow-ord --lib sort::tests 2>&1",shell=True,capture_output=True,text=True,cwd='/home/user/upstream/arrow-rs-wt/impl-b').stdout
    f=sorted({l.split()[1].split('::')[-1] for l in r.splitlines() if l.startswith('test ') and l.endswith('FAILED')})
    print(f"{n}: {'compile error' if 'could not compile' in r else ('new test '+('FAILS' if 'test_sort_sliced_list' in f else 'PASSES')+'; other failing: '+str([x for x in f if x!='test_sort_sliced_list']))}",flush=True)
finally: shutil.copy(G,P)
