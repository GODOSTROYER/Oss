"""Use one pinned Python scheduler on top of its corresponding Ray wheel."""

import argparse
import hashlib
import importlib
import importlib.machinery
import importlib.util
import runpy
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

PIN = "b0190aefc5fe90096a76fa2a5ed05464aab42206"
SCHEDULERS = {
    "16": "ray.autoscaler._private.resource_demand_scheduler",
    "23": "ray.autoscaler.v2.scheduler",
}


class Overlay:
    def __init__(self, root, module):
        self.root = root
        self.module = module

    def find_spec(self, fullname, path, target=None):
        src = self.root.joinpath(*fullname.split("."))
        if fullname == self.module or (
            self.module == SCHEDULERS["23"]
            and fullname == "ray.autoscaler.v2._gang_search"
        ):
            return importlib.util.spec_from_file_location(
                fullname, src.with_suffix(".py")
            )
        if fullname in ("ray.tests", "ray.autoscaler.v2.tests"):
            return importlib.machinery.PathFinder.find_spec(fullname, [str(src.parent)])
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=SCHEDULERS)
    parser.add_argument("repo", type=Path)
    parser.add_argument("--tests", type=Path, help="read tests from a second checkout")
    parser.add_argument("--probe", type=Path, help="run a workload instead of pytest")
    args, extra = parser.parse_known_args()
    module = SCHEDULERS[args.case]
    source = args.repo.resolve() / "python"
    file = source.joinpath(*module.split(".")).with_suffix(".py")
    sys.meta_path.insert(0, Overlay(source, module))
    import ray

    if ray.__commit__ != PIN:
        parser.error(f"expected Ray {PIN}, got {ray.__commit__}")
    loaded = importlib.import_module(module)
    if Path(loaded.__file__).resolve() != file:
        parser.error("wrong scheduler imported")
    print(
        f"Ray {PIN} {module} SHA-256 {hashlib.sha256(file.read_bytes()).hexdigest()}",
        file=sys.stderr,
    )
    if args.case == "23":
        search = importlib.import_module("ray.autoscaler.v2._gang_search")
        search_file = source / "ray/autoscaler/v2/_gang_search.py"
        if Path(search.__file__).resolve() != search_file:
            parser.error("wrong search module imported")
        print(
            f"Gang search SHA-256 {hashlib.sha256(search_file.read_bytes()).hexdigest()}",
            file=sys.stderr,
        )
    if args.probe:
        sys.argv = [str(args.probe), *extra]
        runpy.run_path(str(args.probe), run_name="__main__")
        return

    import pytest

    root = (args.tests or args.repo).resolve() / "python/ray"
    if args.case == "16":
        tests = [root / "tests/test_resource_demand_scheduler.py"]
    else:
        tests = [
            root / "autoscaler/v2/tests" / f"test_{name}.py"
            for name in (
                "scheduler",
                "scheduler_multihost",
                "gang_search",
                "priority_selection",
            )
        ]
    # The source checkout omits compiled Ray extensions. Collect the original
    # tests outside its package hierarchy and skip cluster-wide setup.
    with TemporaryDirectory() as tmp:
        files = []
        for test in tests:
            dest = Path(tmp) / test.name
            dest.write_bytes(test.read_bytes())
            files.append(str(dest))
        raise SystemExit(
            pytest.main(
                [
                    "-q",
                    "--noconftest",
                    "-p",
                    "no:cacheprovider",
                    "--rootdir",
                    tmp,
                    *extra,
                    *files,
                ]
            )
        )


if __name__ == "__main__":
    main()
