# (id, description, [(old,new)], scope) ; scope: 'L' sort_list, 'V' sort_list_view
L,V='L','V'
RL="child_rank(&array.values().slice(first, last - first), options)?"
M=[
("L1","list: range start 0 instead of offsets[0] (rebased by 0)",L,[("let first = offsets[0].as_usize();","let first = 0;")]),
("L2","list: range start offsets[1]",L,[("offsets[0].as_usize()","offsets[1].as_usize()")]),
("L3","list: range start off by one (+1)",L,[("let first = offsets[0].as_usize();","let first = offsets[0].as_usize() + 1;")]),
("L4","list: range start off by one (saturating -1)",L,[("let first = offsets[0].as_usize();","let first = offsets[0].as_usize().saturating_sub(1);")]),
("L5","list: range end offsets[len-1] (last row dropped)",L,[("offsets[array.len()]","offsets[array.len() - 1]")]),
("L6","list: range end = whole child length",L,[("let last = offsets[array.len()].as_usize();","let last = array.values().len();")]),
("L7","list: range end - 1",L,[("let last = offsets[array.len()].as_usize();","let last = offsets[array.len()].as_usize() - 1;")]),
("L8","list: range end + 1",L,[("let last = offsets[array.len()].as_usize();","let last = offsets[array.len()].as_usize() + 1;")]),
("L9","list: rank whole child but still rebase",L,[(RL,"child_rank(array.values().as_ref(), options)?")]),
("L10","list: no rebase of start and end",L,[(".as_usize() - first",".as_usize()")]),
("L11","list: no rebase of start only",L,[("offsets[index as usize].as_usize() - first","offsets[index as usize].as_usize()")]),
("L12","list: no rebase of end only",L,[("offsets[index as usize + 1].as_usize() - first","offsets[index as usize + 1].as_usize()")]),
("L13","list: slice(first, last) (end passed as length)",L,[("slice(first, last - first)","slice(first, last)")]),
("L14","list: slice(0, last - first) (right length, wrong start)",L,[("slice(first, last - first)","slice(0, last - first)")]),
("L15","list: range from first and last VALID row",L,[("offsets[0].as_usize()","offsets[value_indices.first().map_or(0, |&i| i as usize)].as_usize()"),("offsets[array.len()].as_usize()","offsets[value_indices.last().map_or(0, |&i| i as usize + 1)].as_usize()")]),
("L16","list: revert to ranking the whole child (baseline)",L,[(RL,"child_rank(array.values().as_ref(), options)?"),(".as_usize() - first",".as_usize()"),("let last = offsets[array.len()].as_usize();",""),("let first = offsets[0].as_usize();","")]),
("L17","list: range uses value_indices.len() instead of array.len()",L,[("offsets[array.len()]","offsets[value_indices.len()]")]),
("V1","view: range start from first row only (offsets[0])",V,[("let first = first.min(last);","let first = offsets[0].as_usize();")]),
("V2","view: range end from last row only",V,[("last = last.max(start + size);","last = start + size;")]),
("V3","view: range start from last non-empty row (no min)",V,[("first = first.min(start);","first = start;")]),
("V4","view: no size != 0 guard in range loop",V,[("if size != 0 {","{")]),
("V5","view: no empty-row early return in map",V,[("            if size == 0 {\n                return (index, &[][..]);\n            }\n","")]),
("V6","view: V4+V5 together (no empty-row handling)",V,[("if size != 0 {","{"),("            if size == 0 {\n                return (index, &[][..]);\n            }\n","")]),
("V7","view: no first.min(last) for all-empty",V,[("    let first = first.min(last);\n","")]),
("V8","view: range end ignores size",V,[("last.max(start + size)","last.max(start)")]),
("V9","view: min and max swapped",V,[("first = first.min(start)","first = first.max(start)"),("last = last.max(start + size)","last = last.min(start + size)")]),
("V10","view: range end - 1",V,[("last.max(start + size)","last.max(start + size - 1)")]),
("V11","view: range end + 1",V,[("last.max(start + size)","last.max(start + size + 1)")]),
("V12","view: range start + 1",V,[("first.min(start)","first.min(start + 1)")]),
("V13","view: range start - 1 (saturating)",V,[("first.min(start)","first.min(start.saturating_sub(1))")]),
("V14","view: rank whole child but still rebase",V,[(RL,"child_rank(array.values().as_ref(), options)?")]),
("V15","view: no rebase",V,[("offsets[index as usize].as_usize() - first","offsets[index as usize].as_usize()")]),
("V16","view: range start 0 (first forced to 0)",V,[("let first = first.min(last);","let first = 0;")]),
("V17","view: slice(first, last)",V,[("slice(first, last - first)","slice(first, last)")]),
("V18","view: slice(0, last - first)",V,[("slice(first, last - first)","slice(0, last - first)")]),
("V19","view: guard size > 1 (single-element rows missed)",V,[("if size != 0 {","if size > 1 {")]),
("V20","view: empty return for size <= 1",V,[("if size == 0 {","if size <= 1 {")]),
("V21","view: range loop skips the first row",V,[("offsets.iter().zip(sizes.iter())","offsets.iter().zip(sizes.iter()).skip(1)")]),
("V22","view: range loop skips the last row",V,[("offsets.iter().zip(sizes.iter())","offsets.iter().zip(sizes.iter()).take(array.len() - 1)")]),
("V23","view: range over valid rows only",V,[("for (offset, size) in offsets.iter().zip(sizes.iter()) {\n        let (start, size) = (offset.as_usize(), size.as_usize());","for &i in &value_indices {\n        let (start, size) = (offsets[i as usize].as_usize(), sizes[i as usize].as_usize());")]),
("V24","view: empty rows compare as the whole range",V,[("&[][..]","&rank[..]")]),
("V25","view: range indexes offsets by position in value_indices (0..valid count)",V,[("offsets.iter().zip(sizes.iter())","offsets.iter().zip(sizes.iter()).take(value_indices.len())")]),
("V26","view: revert to ranking the whole child (baseline)",V,[("let first = first.min(last);","let (first, last) = (0, array.values().len());"),("            if size == 0 {\n                return (index, &[][..]);\n            }\n","")]),
("V27","view: end not derived from rebased start (end = offset + size)",V,[("let end = start + size;","let end = offsets[index as usize].as_usize() + size;")]),
("V28","view: size guard applied to max only (min sees empty rows)",V,[("    if size != 0 {\n            first = first.min(start);","    first = first.min(start);\n        if size != 0 {")]),
("V29","view: size guard applied to min only (max sees empty rows)",V,[("            last = last.max(start + size);\n        }\n","        }\n        last = last.max(start + size);\n")]),
("V30","view: saturating_sub instead of the empty-row early return",V,[("            if size == 0 {\n                return (index, &[][..]);\n            }\n",""),("offsets[index as usize].as_usize() - first","offsets[index as usize].as_usize().saturating_sub(first)")]),
("V31","view: early return only if the empty row lies before the range",V,[("if size == 0 {","if size == 0 && offsets[index as usize].as_usize() < first {")]),
("V32","view: guard skips rows starting at child offset 0 (tests offset, not size)",V,[("if size != 0 {","if start != 0 {")]),
("V33","view: all-empty resolved by max instead of min",V,[("first.min(last)","first.max(last)")]),
("L18","list: rebase by offsets[index 0 row length] - start uses wrapping by last",L,[("let first = offsets[0].as_usize();","let first = offsets[array.len()].as_usize();"),("let last = offsets[array.len()].as_usize();","let last = offsets[0].as_usize();")]),
("L19","list: child ranked with default options",L,[("last - first), options)","last - first), SortOptions::default())")]),
("V34","view: child ranked with default options",V,[("last - first), options)","last - first), SortOptions::default())")]),
("V35","view: V6 + V7, no empty-row handling at all",V,[("if size != 0 {","{"),("            if size == 0 {\n                return (index, &[][..]);\n            }\n",""),("    let first = first.min(last);\n","")]),
]
def apply(src,m):
    i=src.index("fn sort_list<O"); j=src.index("fn sort_list_view<O"); k=src.index("fn sort_fixed_size_list(")
    a,b=(i,j) if m[2]=='L' else (j,k)
    body=src[a:b]
    for o,n in m[3]:
        assert o in body,(m[0],o)
        body=body.replace(o,n)
    return src[:a]+body+src[b:]
