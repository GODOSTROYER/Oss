"""Generate matched timing and allocation examples for #12071 using the pinned probe."""
import hashlib
from pathlib import Path
import sys

import allocations

SIZE = 4096
SHAPES = (("half", SIZE // 2), ("equal", SIZE), ("plus1", SIZE + 1),
          ("2x", 2 * SIZE), ("4x", 4 * SIZE), ("8x", 8 * SIZE), ("16x", 16 * SIZE))
CODECS = ("for", "zigzag", "alp", "alp_patched")


def names():
    for shape, _ in SHAPES:
        for codec in CODECS:
            for suffix in ("", "_staged"):
                yield f"{codec}_{shape}{suffix}"


DISPATCH = r"""    // With a side argument, verify the first parent rewrite and the ordinary result separately.
    if let Some(side) = std::env::args().nth(1) {
        let defer = match side.as_str() {
            "base" => false,
            "after" => keys.input.len() > source.len(),
            _ => panic!("expected base or after"),
        };
        let parent = DictArray::try_new(keys.input.clone(), encoded.clone())?.into_array();
        let mut ctx = session.create_execution_ctx();
        let first = ctx.try_execute_parent(&parent)?;
        assert_eq!(
            first.as_ref().map(|a| a.encoding_id()),
            (!defer).then(|| encoded.encoding_id()),
            "{name}"
        );
        check::<T>(name, run(false)?, &keys.original, source, &mut ctx)?;
        let decision = if defer { "defer" } else { "push" };
        println!("{name} {} {} {decision}", source.len(), keys.input.len());
        return Ok(());
    }
"""


def render(probe, mode):
    raw = probe.read_bytes()
    if hashlib.sha256(raw).hexdigest() != allocations.PROBE:
        raise ValueError("Expected the pinned rank 05 probe.rs")
    if mode == "timing":
        src = raw.decode()
        anchor = "    for staged in [false, true] {"
        src = src.replace(anchor, DISPATCH + anchor)
    else:
        src = allocations.render(probe)
    src = src.replace("use vortex_alp::alp_rd_encode;\n", "")
    src = src[:src.index("//! The default codes")] + """//! Fixed 4,096-value dictionary and the same prefix of nullable packed u16 codes for every ratio.
//! Global FoR has packed deltas. Patched ALP has an outlier every 50 values.

""" + src[src.index("use std::"):]
    start = src.index("    for (shape, rows, size) in [")
    end = src.index("        let width =", start)
    shapes = "".join(f'        ("{s}", {n:_}),\n' for s, n in SHAPES)
    src = (src[:start] + f"    let size = {SIZE:_}_usize;\n    for (shape, rows) in [\n"
           + shapes + "    ] {\n" + src[end:])
    src = src[:src.index("        let nn = codes(")] + src[src.index("        let signed ="):]
    zz_nn = src.index('            &format!("zigzag_{shape}_nn"),')
    src = src[:src.rindex("        measure::<i64>(", 0, zz_nn)] + src[src.index("        let price ="):]
    alp_nn = '        measure::<f64>(&session, &format!("alp_{shape}_nn"), &nn, &prices, &alp)?;\n'
    src = src.replace(alp_nn, "")
    src = src[:src.index("\n\n        let floats =")] + "\n    }\n    Ok(())\n}\n"
    return src


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] in ("timing", "allocations"):
        sys.stdout.buffer.write(render(Path(sys.argv[2]), sys.argv[1]).encode())
    elif len(sys.argv) == 4 and sys.argv[1] == "compare":
        allocations.compare(Path(sys.argv[2]), Path(sys.argv[3]), names())
    else:
        sys.exit("Usage: ratios.py timing|allocations probe.rs | ratios.py compare BASE.tsv AFTER.tsv")
