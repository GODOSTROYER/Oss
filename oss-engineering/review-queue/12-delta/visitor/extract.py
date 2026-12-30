"""Compile the selected Delta visitor body with a counted Rust HashSet and test rows."""

import argparse
import os
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

EXPECTED = {
    "base": (
        "e4ee5a053a5808cca42125f216681f95a5b5f389fd828c9159790b7d2efb8109",
        "d0877126c0eb564a42b1ef6cca5cab4f6cbd910dc6f055fd202c98d69304ac7c",
    ),
    "after": (
        "b60a6a506d2e48c08421d2f1b042229aa78a8054f850b0803e689acefc78a684",
        "7a7d3d760711dd25f6dd05690f1f23fd05bf11e6bd2c7cb8396de17d78b3452b",
    ),
}


def block(text, start, terminator):
    if text.count(start) != 1:
        raise ValueError(f"Expected a unique {start!r}")
    begin = text.index(start)
    return text[begin : text.index(terminator, begin) + len(terminator)]


def snippets(tree, version):
    root = tree / "kernel/src"
    files = [
        (root / d / "mod.rs").read_bytes() for d in ("incremental_scan", "log_replay")
    ]
    if tuple(sha256(f).hexdigest() for f in files) != EXPECTED[version]:
        raise ValueError(f"Unexpected {version} source files")
    scan, replay = (f.decode() for f in files)
    chunks = [
        block(
            replay,
            "#[derive(Debug, Hash, Eq, PartialEq, Clone)]\npub struct FileActionKey",
            "\n}",
        ),
        block(replay, "pub(crate) struct FileActionInfo", "\n}"),
        block(scan, "struct IncrementalDedupVisitor<", "\n}"),
    ]
    if version == "base":
        chunks.extend(
            [
                "impl FileActionDeduplicator<'_> {",
                block(replay, "    pub(crate) fn check_and_record_seen(", "\n    }"),
                "}",
                "impl IncrementalDedupVisitor<'_, '_> {",
            ]
        )
    else:
        chunks.append("impl IncrementalDedupVisitor<'_> {")
    chunks.extend([block(scan, "    fn visit<'a>(&mut self,", "\n    }"), "}"])
    return "\n".join(chunks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as scratch:
        src = Path(scratch) / "selected.rs"
        for version in ("base", "after"):
            src.write_text(snippets(getattr(args, version), version) + "\n")
            binary = Path(scratch) / version
            run(
                [
                    "rustc",
                    "--edition=2024",
                    "--cfg",
                    version,
                    "-o",
                    binary,
                    "-Copt-level=1",
                    "-Ccodegen-units=1",
                    Path(__file__).with_name("visitor.rs"),
                ],
                check=True,
                env={**os.environ, "DELTA_VISITOR": str(src)},
            )
            run([binary], check=True)


if __name__ == "__main__":
    main()
