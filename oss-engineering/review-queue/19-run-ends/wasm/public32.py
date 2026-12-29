"""Build and run the rank 18 or 19 public-API checks in fresh wasm32-wasip1 targets."""

import argparse
import json
import os
import re
import subprocess
import tomllib
from hashlib import sha256
from pathlib import Path

TARGET = "wasm32-wasip1"
LOCK = "75bcb81081356c3087610f3942c0b08f6d8e20b46067f6620d5bd14040e72daf"
VIEWS = "18-listview"
RUNS = "19-run-ends"
# 39b2dd79476c45c1500820fcf873ecce716c9dcd and each separate patch.
FILES = {
    VIEWS: (
        "arrow-select/src/concat.rs",
        "18be20918a3224576a08defbd4667c85f4be150b5dfd57383348978623f6a2fe",
        "ec34826e80f4a6aaf9410fbc9cacccc1ae134e09e1ad6a354083afdbcbc8c8bc",
    ),
    RUNS: (
        "arrow-data/src/transform/run.rs",
        "fe76479a10c4b7fda2e31d9485bfa38fe7fea35100d98694f324686a844e36b3",
        "ebcae37d6233d7ab29f532bb863b476c53b44af50a6598fd0c53b33b917e68ec",
    ),
}
PROBES = {
    VIEWS: {
        "views": (
            "proposals/controls.rs",
            "8fcad4a471e8b0dc5664f330d22cb88acaf3dd2df4eca3bc83e989ff4d080e7e",
        )
    },
    RUNS: {
        "runs": ("oracle.rs", "46e654bcb87ce058ae090de622e8703910d5b1c304c3c8927940427f3d9f9bff"),
        "wide": (
            "wide_tail.rs",
            "dab3739c58adb5b348b2c13e6a5acc2bdaa77b66c2a8b6de18d85f706bfd0ba8",
        ),
    },
}
RUNNER = """const { WASI } = require("node:wasi");
const wasi = new WASI({ version: "preview1", args: process.argv.slice(2), env: {}, preopens: {}, returnOnExit: true });
const module32 = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[2]));
const instance = new WebAssembly.Instance(module32, wasi.getImportObject());
process.exitCode = wasi.start(instance);
"""


def verified(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected SHA-256 for {path}")
    print(digest, path.name, flush=True)
    return data


def prepare(case, tree, side, job):
    print(f"Preparing {case.name} {side}", flush=True)
    for rank, (path, old, new) in FILES.items():
        verified(tree / path, new if side == "after" and rank == case.name else old)
    verified(
        tree / "arrow-buffer/src/native.rs",
        "24087a38ac7a6126fdc388d36b4bd3c38846bf7d5ff177036d205810bb1e5308",
    )
    verified(
        tree / "Cargo.toml", "3c223914ff1730a3950aab4867e5b52d854270879449770b5e3b1d5875a04bbb"
    )
    lock = verified(tree / "Cargo.lock", LOCK)
    bins = job / "src/bin"
    bins.mkdir(parents=True)
    (job / "Arrow.lock").write_bytes(lock)
    (job / "Cargo.lock").write_bytes(lock)
    (job / "runner.cjs").write_text(RUNNER, encoding="utf-8")
    for name, (path, digest) in PROBES[case.name].items():
        (bins / f"{name}.rs").write_bytes(verified(case / path, digest))
    deps = ["arrow-data", "arrow-buffer", "arrow-schema"]
    manifest = (
        '[package]\nname="check-arrow-32"\nversion="0.0.0"\nedition="2024"\n\n[dependencies]\n'
    )
    if case.name == VIEWS:
        manifest += 'rand = "=0.10.5"\n'
        deps.extend(["arrow-array", "arrow-select"])
    for dep in deps:
        location = json.dumps(str(tree / dep), ensure_ascii=False)
        manifest += f"{dep} = {{ path = {location} }}\n"
    (job / "Cargo.toml").write_text(manifest, encoding="utf-8")


def packages(data):
    return {
        (p["name"], p["version"], p.get("source"), p.get("checksum"))
        for p in tomllib.loads(data.decode())["package"]
    }


def check_lock(job, rank):
    pinned = packages(verified(job / "Arrow.lock", LOCK))
    actual = packages((job / "Cargo.lock").read_bytes())
    extra = actual - pinned
    if extra != {("check-arrow-32", "0.0.0", None, None)}:
        raise ValueError(f"Unexpected packages compared with Arrow.lock: {extra}")
    local = {name for name, _, source, _ in actual if source is None}
    wanted = {"arrow-bit-utils", "arrow-buffer", "arrow-data", "arrow-schema", "check-arrow-32"}
    if rank == VIEWS:
        wanted.update({"arrow-array", "arrow-select", "arrow-cmp"})
        if not any(p[:2] == ("rand", "0.10.5") for p in actual):
            raise ValueError("Expected rand 0.10.5")
    if local != wanted:
        raise ValueError(f"Unexpected local packages: {local}")
    print(f"Verified {len(actual) - 1} dependencies against Arrow.lock", flush=True)
    return actual


def validate(name, side, code, output):
    if code:
        panic = (
            r"panicked at [^\n]*arrow-data/src/transform/run\.rs:90:53:\s+"
            r"called `Option::unwrap\(\)` on a `None` value"
        )
        if (
            name == "wide"
            and side == "base"
            and code > 0
            and re.search(panic, output.replace("\\", "/"))
        ):
            print("Observed the base run-end conversion panic at run.rs:90:53", flush=True)
            return
        raise ValueError(f"{side}/{name} exited {code}")
    lines = output.splitlines()
    if name == "wide":
        expected = ["Wide Int64 tail passed on 32-bit target"]
    elif name == "runs":
        expected = [f"Int{w} 9472 outputs, 216320 requests, 329732 rows" for w in (16, 32, 64)]
    else:
        lines = [line for line in lines if line.startswith("child-")]
        lengths = [524288, 2097152, 8388608, 524288, 2097152, 2097152, 32820, 66560, 65536]
        if side == "after":
            lengths[:3] = [262144] * 3
            lengths[4] = 262144
            lengths[7] = 65536
        cases = [
            "2",
            "8",
            "32",
            "unsliced",
            "random-local-8",
            "random-full-8",
            "compact-mixed",
            "near-full-1024",
            "pretrimmed-1024",
        ]
        expected = [f"child-{n} {v}" for n, v in zip(cases, lengths, strict=True)]
    if lines != expected:
        raise ValueError(f"Unexpected {side}/{name} results: {lines}")
    if name == "wide" and side == "base":
        raise ValueError("Missing the expected base wide-tail conversion panic")


def execute(job, name, side, binary):
    proc = subprocess.run(
        ["node", "--no-warnings", job / "runner.cjs", binary, side],
        cwd=job,
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    (job / f"{name}.log").write_text(proc.stdout, encoding="utf-8")
    print(f"{side}/{name} exit {proc.returncode}", proc.stdout, sep="\n", flush=True)
    validate(name, side, proc.returncode, proc.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, help="18-listview or 19-run-ends review folder")
    parser.add_argument("base", type=Path, help="clean Arrow checkout")
    parser.add_argument("after", type=Path, help="checkout with only this case applied")
    parser.add_argument("output", type=Path, help="new directory outside both trees")
    parser.add_argument(
        "--prepare-only", action="store_true", help="no Cargo, Rust or Node execution"
    )
    args = parser.parse_args()
    case, base, after, out = (p.resolve() for p in (args.case, args.base, args.after, args.output))
    if case.name not in FILES or any(out.is_relative_to(p) for p in (base, after, case)):
        parser.error("check case name and output location")
    out.mkdir()
    for side, tree in (("base", base), ("after", after)):
        prepare(case, tree, side, out / side)
    if args.prepare_only:
        print("Preparation only. No build or target execution.")
        return
    for tool in ("rustc", "cargo", "node"):
        subprocess.run([tool, "--version"], cwd=out, check=True)
    base_lock = None
    for side in ("base", "after"):
        job = out / side
        target = job / "target"
        env = dict(
            os.environ,
            CARGO_TARGET_DIR=str(target),
            CARGO_BUILD_JOBS="1",
            CARGO_PROFILE_DEV_DEBUG="0",
            CARGO_INCREMENTAL="0",
        )
        subprocess.run(
            ["cargo", "build", "--offline", "--target", TARGET], cwd=job, env=env, check=True
        )
        resolved = check_lock(job, case.name)
        if side == "base":
            base_lock = resolved
        elif resolved != base_lock:
            raise ValueError("Base and patched dependency selections differ")
        for name in PROBES[case.name]:
            execute(job, name, side, target / TARGET / "debug" / f"{name}.wasm")


if __name__ == "__main__":
    main()
