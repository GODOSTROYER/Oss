"""Plain ALP expansion sweep. Reuse the pinned ordinary Callgrind window."""
import csv
import hashlib
from pathlib import Path
import sys

import ir_probe


def fixtures():
    for size in (64, 4096, 32768):
        grid = [("equal", size), ("plus1", size + 1), ("9_8", 9*size//8), ("5_4", 5*size//4),
                ("3_2", 3*size//2), ("7_4", 7*size//4), ("2x", size*2), ("4x", size*4)]
        for shape, n in grid:
            name = ("small_" if size == 64 else "") + f"alp_{size}_{shape}"
            yield dict(name=name, values=size, rows=n, shape=shape, after_route="defer" if n > size else "push")


ROUTE = r'''        assert!(packed.input.is::<BitPacked>() && packed.input.dtype().is_nullable());
        {
            let parent = DictArray::try_new(packed.input.clone(), alp.clone())?.into_array();
            let first = ctx.try_execute_parent(&parent)?;
            let defer = match std::env::var("V05_SIDE").as_deref() {
                Ok("base") => false,
                Ok("after") => rows > size,
                _ => panic!("set V05_SIDE to base or after"),
            };
            assert_eq!(
                first.as_ref().map(|a| a.encoding_id()),
                (!defer).then(|| alp.encoding_id()),
                "{size} {shape}"
            );
        }
        measure::<f64>(&session, &format!("alp_{size}_{shape}"), &packed, &prices, &alp)?;
    }
    Ok(())
}
'''


def render(path):
    raw = path.read_bytes()
    if ir_probe.SOURCES.get(hashlib.sha256(raw).hexdigest()) != "main":
        raise ValueError("Expected the pinned probe.rs")
    src = ir_probe.render(raw)
    for unused in ("vortex_alp::alp_rd_encode", "vortex_array::scalar::Scalar",
                   "vortex_fastlanes::FoR", "vortex_zigzag::zigzag_encode"):
        src = src.replace(f"use {unused};\n", "")
    shapes = "".join(f'        ("{f["shape"]}", {f["rows"]}, {f["values"]}_usize),\n' for f in fixtures())
    intro = src[:src.index("    for (shape, rows, size)")]
    keys = src[src.index("        let width ="):src.index("        let offsets =")]
    prices = src[src.index("        let price ="):src.index("        measure::<f64>")]
    return intro + "    for (shape, rows, size) in [\n" + shapes + "    ] {\n" + keys + prices + ROUTE


def compare(folder):
    import check_ir
    cases = list(fixtures())
    rows = check_ir.compare(folder, "alp", cases)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["values", "rows", "shape", "after_route", "base_1", "base_2", "after_1", "after_2", "ratio"])
    for f, row in zip(cases, rows, strict=True):
        writer.writerow([f["values"], f["rows"], f["shape"], f["after_route"], *row[3:]])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "prepare":
        sys.stdout.buffer.write(render(Path(sys.argv[2])).encode())
    elif len(sys.argv) == 2:
        compare(Path(sys.argv[1]))
    else:
        sys.exit("Usage: alp_ir.py prepare probe.rs | alp_ir.py FOLDER")
