"""Run selected Arrow Rust code on wasm32 without building Arrow or invoking Cargo."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("base", type=Path, help="unmodified Arrow Rust source at 39b2dd7")
parser.add_argument(
    "queue", type=Path, help="directory with 18-listview and 19-run-ends"
)
parser.add_argument("output", type=Path, help="new, disposable output directory")
parser.add_argument(
    "--checked", type=Path, help="cached num-traits 0.2.19 src/ops/checked.rs"
)
args = parser.parse_args()
out = args.output.resolve()
out.mkdir()
here = Path(__file__).resolve().parent


def source(path, expected):
    data = path.read_bytes()
    if hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != expected:
        raise ValueError(f"Unexpected source revision for {path}")
    return data.decode()


def section(text, start, end):
    i = text.index(start)
    return text[i : text.index(end, i)]


def revised(case, file, old_id, new_id):
    target = out / file
    target.parent.mkdir(parents=True)
    target.write_text(source(args.base / file, old_id))
    patch = args.queue / case / "change.diff"
    subprocess.run(
        ["git", "apply", "--no-index", "--include=" + file, patch.resolve()],
        cwd=out,
        env={**os.environ, "GIT_CEILING_DIRECTORIES": str(out.parent)},
        check=True,
    )
    return source(target, new_id)


native = source(
    args.base / "arrow-buffer/src/native.rs", "fc0c37be97bd5466edd3dad24d7a8ce8c1e21908"
)
run = revised(
    "19-run-ends",
    "arrow-data/src/transform/run.rs",
    "7beeb0a7108b88561fcf05366bfd663a8cdc12e7",
    "4485b86664938511fed658ef2afe88de2be21c70",
)
views = revised(
    "18-listview",
    "arrow-select/src/concat.rs",
    "cfa38980b915cd4b4da392baf6e1d3e3a997033e",
    "860bdf2ab3c0c360161417a1471b1d503edf63bd",
)
checked = args.checked
if checked is None:
    cache = Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo")) / "registry/src"
    checked = next(cache.glob("*/num-traits-0.2.19/src/ops/checked.rs"), None)
if checked is None:
    parser.error("provide --checked pointing to the cached num-traits 0.2.19 source")
data = checked.read_bytes()
if (
    hashlib.sha256(data).hexdigest()
    != "01e6379bf1d8eeca9dcf8bb5397e419e898e4043b57b0e2470e225bc27e81e6a"
):
    raise ValueError("Unexpected num-traits checked.rs")
helpers = (
    section(native, "mod private {", "native_integer!(i128);")
    + section(native, "pub trait ToByteSlice:", "#[cfg(test)]")
    + "use core::ops::Add;\n"
    + section(
        data.decode(),
        "pub trait CheckedAdd:",
        "checked_impl!(CheckedAdd, checked_add, isize);",
    )
)
body = section(run, "type ExtendArrays =", "/// Process extends using batch operations")
loop = section(
    views, "    let mut children = Vec::with_capacity(lists.len());", "    let values:"
)
fault = (
    body[body.index("fn build_extend_arrays") :]
    .replace("fn build_extend_arrays", "fn narrow_first")
    .replace("|r| *r <= start", "|r| r.as_usize() <= start.as_usize()")
)
if "fn narrow_first" not in fault or "r.as_usize()" not in fault:
    raise ValueError("missing negative control")
(out / "parts.rs").write_text(helpers + body + fault)
(out / "views.rs").write_text("{\n" + loop + "\n(base, children)\n}\n")
(out / "check.rs").write_bytes((here / "check32.rs").read_bytes())
rustc = os.environ.get("RUSTC", "rustc")
print(subprocess.check_output([rustc, "--version"], text=True).strip(), flush=True)
subprocess.run(
    [
        rustc,
        "--edition=2024",
        "--target=wasm32-wasip1",
        "-Ccodegen-units=1",
        "-Coverflow-checks=yes",
        "check.rs",
        "-o",
        "check.wasm",
    ],
    cwd=out,
    check=True,
)
runner = """
const {WASI} = require('node:wasi');
const wasi = new WASI({version: 'preview1', args: [], env: {}, preopens: {}, returnOnExit: true});
const mod = new WebAssembly.Module(require('node:fs').readFileSync('check.wasm'));
console.log('Node', process.version, 'WASI preview1');
process.exitCode = wasi.start(new WebAssembly.Instance(mod, wasi.getImportObject()));
"""
subprocess.run(["node", "--no-warnings", "-e", runner], cwd=out, check=True)
