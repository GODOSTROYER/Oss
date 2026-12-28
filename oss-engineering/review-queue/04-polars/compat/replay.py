"""Compare the two private Polars wrappers using matching cursor sources."""

import argparse
import subprocess
import tempfile
from pathlib import Path
from textwrap import indent

PLAN = "crates/polars-plan/src/dsl/serializable_plan.rs"
CURSOR = "crates/polars-utils/src/chunked_bytes_cursor.rs"
IMPORT = "use polars_utils::chunked_bytes_cursor::FixedSizeChunkedBytesCursor;"


def module(root, name):
    source = (root / PLAN).read_text(encoding="utf-8")
    start = source.index("/// Serialization wrapper")
    body = source[start : source.index("#[cfg(test)]", start)]
    if body.count(IMPORT) != 1:
        raise ValueError(f"Unexpected cursor import in {root / PLAN}")
    body = body.replace(IMPORT, "use super::cursor::FixedSizeChunkedBytesCursor;")
    cursor = (root / CURSOR).read_text(encoding="utf-8")
    return f"""
mod {name} {{
    use super::*;

    #[allow(dead_code)]
    pub(super) mod cursor {{
{indent(cursor, "        ")}
    }}

{indent(body, "    ")}
    access_wrapper!();
}}
"""


def run_prebuilt(project, artifacts, code):
    # Accept both flat Cargo deps and the nightly per-crate build directories.
    args = ["rustc", "--edition=2024", "--cfg", 'feature="serde"']
    paths = sorted(
        {
            p.parent
            for p in artifacts.rglob("*")
            if p.suffix in {".rlib", ".so", ".dylib", ".dll", ".a"}
        }
    )
    for path in paths:
        args.extend(["-L", f"dependency={path}", "-L", f"native={path}"])
    for name in ("polars_core", "polars_utils", "serde", "serde_json", "bytes"):
        libs = list(artifacts.rglob(f"lib{name}-*.rlib"))
        if len(libs) != 1:
            raise ValueError(
                f"Expected one {name} build in {artifacts}, got {len(libs)}"
            )
        # The pinned nightly can split library metadata into a separate file.
        for file in (libs[0].with_suffix(".rmeta"), libs[0]):
            if file.is_file():
                args.extend(["--extern", f"{name}={file}"])
    with tempfile.TemporaryDirectory() as work:
        root = Path(work).resolve()
        source, program = root / "compat.rs", root / "compat"
        source.write_text(code, encoding="utf-8")
        result = subprocess.run(
            [*args, source, "-o", program], check=False, cwd=project
        )
        if result.returncode:
            raise SystemExit(result.returncode)
        subprocess.run([program], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--example", type=Path, help="Generate a new Rust example")
    group.add_argument(
        "--prebuilt", type=Path, help="Use an existing Cargo profile directory"
    )
    args = parser.parse_args()
    if (args.before / PLAN).read_bytes() == (args.after / PLAN).read_bytes():
        parser.error("The two wrapper sources must differ")
    code = Path(__file__).with_name("checks.rs").read_text(encoding="utf-8")
    code += module(args.before, "before") + module(args.after, "after")
    if args.example:
        args.example.parent.mkdir(parents=True, exist_ok=True)
        with args.example.open("x", encoding="utf-8") as out:
            out.write(code)
    else:
        run_prebuilt(args.before.resolve(), args.prebuilt.resolve(), code)


if __name__ == "__main__":
    main()
