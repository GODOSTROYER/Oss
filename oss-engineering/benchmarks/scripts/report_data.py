"""Read complete paired runs for the sliced-list report. No third-party dependencies."""
import json
import math
import re
import statistics
import zipfile
from pathlib import Path

SIDES = ("base", "cand")
TITLES = {
    f"sort {sliced}{kind}<i64>{shape} to indices 2^12"
    for sliced in ("", "sliced ")
    for kind in ("list", "list_view")
    for shape in ("[4]", "[0-8] nulls")
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def change(ratio):
    """Show a signed percent change, suppressing a minus sign on rounded zero."""
    pct = round(100 * (ratio - 1), 1)
    return f"{pct:+.1f}%" if pct else "0.0%"


def read_json(path):
    return json.loads(path.read_text())


LIST_TITLES = {title for title in TITLES if "list<i64>" in title}


def read_criterion(root, expected_titles=TITLES):
    """Verify run order, all pairs and sizes, then reconstruct each median from samples."""
    root = Path(root)
    if root.suffix == ".zip":
        with zipfile.ZipFile(root) as archive:
            names = archive.namelist()
            require(len(names) == len(set(names)), "duplicate files in Criterion archive")
            require(archive.testzip() is None, "damaged Criterion archive")
            return _read_criterion(zipfile.Path(archive), expected_titles)
    return _read_criterion(root, expected_titles)


def _read_criterion(root, expected_titles):
    meta = read_json(root / "meta.json")
    require(set(meta["uncommitted"]) == set(SIDES) and not any(meta["uncommitted"].values()),
            "Criterion worktrees had uncommitted changes")
    require(meta["args"]["bench"] == "sort_kernel" and meta["args"]["filter"] == "list",
            "unexpected benchmark selection")
    for key, length in (("commits", 40), ("binaries", 64)):
        if key == "binaries" and key not in meta:  # The original runner stored commits only.
            continue
        labels = meta[key]
        require(set(labels) == set(SIDES) and labels["base"] != labels["cand"] and
                all(re.fullmatch(rf"[a-f0-9]{{{length}}}", label) for label in labels.values()),
                f"invalid or identical {key}")
    n = meta["args"]["rounds"]
    require(isinstance(n, int) and n >= 2 and n % 2 == 0 and meta.get("finished"),
            "incomplete or unbalanced Criterion run")
    expected = [(r, s) for r in range(1, n + 1) for s in (SIDES if r % 2 else reversed(SIDES))]
    require([(r["round"], r["side"]) for r in meta["runs"]] == expected,
            "missing, duplicated or out-of-order Criterion pair")
    require({d.name for d in root.iterdir() if d.name.startswith("round")} == {f"round{r:02}" for r, _ in expected},
            "unexpected Criterion round directories")
    data, titles = {}, {}
    for run in meta["runs"]:
        rnd, side = f"round{run['round']:02}", run["side"]
        directory = root / rnd / side
        seen = set()
        for path in directory.iterdir():
            if not path.is_dir():
                continue
            name = path.name
            title = read_json(path / "benchmark.json")["title"]
            require(title not in seen and titles.setdefault(name, title) == title,
                    f"duplicate or changed benchmark in {path}")
            seen.add(title)
            samples = read_json(path / "sample.json")
            times, iters = samples["times"], samples["iters"]
            require(len(times) == len(iters) == 100 and
                    all(x > 0 and math.isfinite(x) for x in times + iters) and
                    all(int(x) == x for x in iters),
                    f"invalid Criterion samples in {path}")
            med = statistics.median(t / i for t, i in zip(times, iters))
            estimate = read_json(path / "estimates.json")["median"]["point_estimate"]
            require(math.isclose(estimate, med, rel_tol=1e-12), f"median differs from samples in {path}")
            data.setdefault(name, {"base": {}, "cand": {}})[side][rnd] = med
        require(seen == expected_titles and run["benches"] == len(seen), f"unexpected cases in {directory}")
    require(len(data) == len(expected_titles), "inconsistent Criterion directories")
    return meta, data, titles


def read_comparison(root):
    """Read the interactive summary tools' input, including older interleaved runs."""
    root = Path(root)
    if root.suffix == ".zip":
        with zipfile.ZipFile(root) as archive:
            meta = read_json(zipfile.Path(archive, "meta.json"))
    else:
        meta = read_json(root / "meta.json")
    require(meta.get("finished") and meta["runs"], "interrupted benchmark run")
    args = meta["args"]
    if args["bench"] == "sort_kernel" and args["filter"] == "list" and "uncommitted" in meta:
        expected = LIST_TITLES if meta["runs"][0]["benches"] == len(LIST_TITLES) else TITLES
        _, data, titles = read_criterion(root, expected)
        return data, titles

    # Older exports and unrelated suites may use nested Criterion groups, different
    # sample counts, and no commit metadata. Still require complete paired rounds.
    require(root.is_dir(), "extract older or unrelated benchmarks to a directory first")
    data, titles = {}, {}
    expected = {f"round{r:02}" for r in range(1, args["rounds"] + 1)}
    require({d.name for d in root.glob("round*")} == expected, "unexpected rounds")
    for rnd in sorted(expected):
        for side in SIDES:
            directory = root / rnd / side
            for estimates in directory.rglob("estimates.json"):
                path = estimates.parent
                name = str(path.relative_to(directory))
                title = read_json(path / "benchmark.json").get("title", name) if (path / "benchmark.json").exists() else name
                require(titles.setdefault(name, title) == title, f"changed benchmark {name}")
                value = read_json(estimates)["median"]["point_estimate"]
                require(value > 0 and math.isfinite(value), f"invalid median in {estimates}")
                data.setdefault(name, {"base": {}, "cand": {}})[side][rnd] = value
    require(data and all(set(case[s]) == expected for case in data.values() for s in SIDES),
            "incomplete comparison")
    return data, titles


def tsv(path):
    if isinstance(path, str):
        path = Path(path)
    return [line.split("\t") for line in path.read_text().splitlines()]


def read_harness(root, commits, rounds=8):
    root = Path(root)
    for directory in (root, root.parent / "harness-one-codegen-unit"):
        for side, commit in commits.items():
            require((directory / f"{side}.commit").read_text().strip() == commit,
                    f"wrong {side} commit in {directory}")
            alloc = f"alloc-{side}.tsv"
            require((directory / alloc).read_bytes() == (root / alloc).read_bytes(),
                    f"allocation totals differ between profiles in {alloc}")
        require((directory / "instructions.done").exists(), f"unfinished counts in {directory}")
    cases = (root / "cases.txt").read_text().splitlines()
    require(len(cases) == len(set(cases)) == 58, "incomplete harness case list")
    return read_timing(root, cases, rounds)


def read_timing(root, cases, rounds):
    """Validate the case order and all baseline/candidate timing files."""
    require(cases and len(cases) == len(set(cases)) and cases == (root / "cases.txt").read_text().splitlines(),
            "unexpected timing cases")
    require(rounds > 0 and rounds % 2 == 0, "a positive even number of timing rounds is required")
    expected = {f"timing-{s}-{r}.tsv" for s in SIDES for r in range(1, rounds + 1)}
    actual = {p.name for p in root.iterdir() if p.name.startswith("timing-") and p.name.endswith(".tsv")}
    require(actual == expected, "incomplete timing pairs")
    times = {key: {"base": {}, "cand": {}} for key in cases}
    for r in range(1, rounds + 1):
        require((root / f"timing-round-{r}.done").exists(), f"unfinished harness round {r}")
        for side in SIDES:
            path = root / f"timing-{side}-{r}.tsv"
            rows = tsv(path)
            require([row[0] for row in rows] == cases, f"missing or duplicate case in {path}")
            for name, med, low, count in rows:
                require(count == "41" and 0 < float(low) <= float(med) < math.inf,
                        f"invalid samples for {name} in {path}")
                times[name][side][r] = float(med)
    return times


def paired_counts(path, cases):
    """Read the 4,096-row or tiny instruction table, rejecting incomplete pairs."""
    counts = {}
    for side, *key, instructions in tsv(path):
        key = tuple(key)
        row = counts.setdefault(key, {})
        require(side in SIDES and side not in row and int(instructions) > 0, f"invalid row in {path}")
        row[side] = int(instructions)
    require(set(counts) == cases and all(len(row) == 2 for row in counts.values()),
            f"missing instruction pair in {path}")
    return counts


def read_mre(path):
    lines = Path(path).read_text().splitlines()
    require(len(lines) == 10, "expected five reproducer runs")
    pairs = []
    for whole, sliced in zip(lines[::2], lines[1::2]):
        require(whole.startswith("whole array, 1 call: ") and sliced.startswith("same rows, 32 slices: "),
                "unexpected reproducer output")
        pair = (whole.split(": ", 1)[1], sliced.split(": ", 1)[1])
        for duration in pair:
            value = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)(?:s|ms|µs|ns)", duration)
            require(value is not None and float(value[1]) > 0, f"invalid duration: {duration}")
        pairs.append(pair)
    return pairs
