import subprocess, sys, os
WT='/home/user/upstream/arrow-rs-wt/final2'
P=WT+'/arrow-ord/src/sort.rs'
orig=open(P).read()
LIST_SLICE='    let rank = child_rank(&array.values().slice(first, last - first), options)?;\n'
VIEW_SLICE='    let values = array.values().slice(min_offset, max_end - min_offset);\n'
M=[
 ('L2 list: range start offsets[1]', '    let first = offsets.first().as_usize();', '    let first = offsets[1].as_usize();'),
 ('L5 list: range end offsets[len-1]', '    let last = offsets.last().as_usize();', '    let last = offsets[array.len() - 1].as_usize();'),
 ('L9 list: rank whole child, still rebase', LIST_SLICE, '    let rank = child_rank(array.values().as_ref(), options)?;\n'),
 ('L10 list: no rebase', "            let end = offsets[index as usize + 1].as_usize() - first;\n            let start = offsets[index as usize].as_usize() - first;", "            let end = offsets[index as usize + 1].as_usize();\n            let start = offsets[index as usize].as_usize();"),
 ('L11 list: no rebase of start', "            let start = offsets[index as usize].as_usize() - first;", "            let start = offsets[index as usize].as_usize();"),
 ('L12 list: no rebase of end', "            let end = offsets[index as usize + 1].as_usize() - first;", "            let end = offsets[index as usize + 1].as_usize();"),
 ('L13 list: slice(first, last)', LIST_SLICE, '    let rank = child_rank(&array.values().slice(first, last), options)?;\n'),
 ('L14 list: slice(0, last - first)', LIST_SLICE, '    let rank = child_rank(&array.values().slice(0, last - first), options)?;\n'),
 ('L19 list: child ranked with default options', LIST_SLICE, '    let rank = child_rank(&array.values().slice(first, last - first), SortOptions::default())?;\n'),
 ('V1 view: range start from first row only', '            min_offset = min_offset.min(offset);', '            if min_offset == usize::MAX { min_offset = offset; }'),
 ('V3 view: no min (last non-empty row wins)', '            min_offset = min_offset.min(offset);', '            min_offset = offset;'),
 ('V2 view: no max (last non-empty row wins)', '            max_end = max_end.max(offset + size);', '            max_end = offset + size;'),
 ('V5 view: no empty-row early return', "            if size == 0 {\n                return (index, &[][..]);\n            }\n", ""),
 ('V7 view: no min_offset.min(max_end)', '    let min_offset = min_offset.min(max_end);\n', ''),
 ('V8 view: range end ignores size', '            max_end = max_end.max(offset + size);', '            max_end = max_end.max(offset);'),
 ('V9 view: min and max swapped', "            min_offset = min_offset.min(offset);\n            max_end = max_end.max(offset + size);", "            min_offset = min_offset.max(offset);\n            max_end = max_end.min(offset + size);"),
 ('V14 view: rank whole child, still rebase', VIEW_SLICE, '    let values = array.values().clone();\n'),
 ('V15 view: no rebase', "            let start = offsets[index as usize].as_usize() - min_offset;", "            let start = offsets[index as usize].as_usize();"),
 ('V17 view: slice(min_offset, max_end)', VIEW_SLICE, '    let values = array.values().slice(min_offset, max_end);\n'),
 ('V18 view: slice(0, max_end - min_offset)', VIEW_SLICE, '    let values = array.values().slice(0, max_end - min_offset);\n'),
 ('V24 view: empty rows compare as the whole range', "                return (index, &[][..]);", "                return (index, &rank[..]);"),
 ('V30 view: saturating_sub instead of early return', "            if size == 0 {\n                return (index, &[][..]);\n            }\n            let start = offsets[index as usize].as_usize() - min_offset;", "            let start = offsets[index as usize].as_usize().saturating_sub(min_offset);"),
 ('V31 view: early return only for empty rows before the range', "            if size == 0 {", "            if size == 0 && offsets[index as usize].as_usize() < min_offset {"),
 ('V33 view: all-empty resolved by max', '    let min_offset = min_offset.min(max_end);\n', '    let max_end = max_end.max(min_offset);\n'),
 ('V34 view: child ranked with default options', '    let rank = child_rank(&values, options)?;', '    let rank = child_rank(&values, SortOptions::default())?;'),
 ('V19 view: guard size > 1', '        if size != 0 {', '        if size > 1 {'),
 ('V21 view: range loop skips the first row', 'for (offset, size) in offsets.iter().zip(sizes.iter()) {', 'for (offset, size) in offsets.iter().zip(sizes.iter()).skip(1) {'),
 ('V4 view: no size guard in range loop (benign: wider range)', '        if size != 0 {', '        if true {'),
 ('L16 list: baseline code (benign: performance only)', None, None),
]
out=open(sys.argv[1],'w')
try:
    for name,old,new in M:
        if old is None:
            continue
        assert orig.count(old)==1,(name,orig.count(old))
        open(P,'w').write(orig.replace(old,new))
        r=subprocess.run(['cargo','test','-p','arrow-ord','--lib','sort'],cwd=WT,capture_output=True,text=True,env=dict(os.environ,CARGO_BUILD_JOBS='3'))
        txt=r.stdout+r.stderr
        if 'error[' in txt or 'error: could not compile' in txt:
            res='DID NOT COMPILE'
        else:
            failed=sorted(set(l.split()[1] for l in r.stdout.splitlines() if l.startswith('test ') and l.rstrip().endswith('FAILED')))
            res=('caught by: '+', '.join(f.split('::')[-1] for f in failed)) if failed else 'SURVIVES'
        out.write(f'{name}\t{res}\n'); out.flush()
finally:
    open(P,'w').write(orig)
out.write('done\n')
