"""Recompute the additional searches, overlap table and unique PR totals offline."""

import csv
import gzip
import json
from collections import defaultdict

from check import HERE, QUEUE, matches, queries, require, targets

FOLDER = HERE / "followup"


def read_paths(directory):
    return json.loads(gzip.decompress((directory / "paths.json.gz").read_bytes()))


def collect(repo):
    groups = defaultdict(set)
    searches = set()
    ranks = set()
    with (FOLDER / "queries.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            scope, project, query = row["pass"], row["repository"], row["query"]
            require(scope in ("updates", "open"), "unexpected search scope")
            if scope == "updates":
                require(project in repo.values() and not row["rank"], "bad update search")
                require(query.startswith("updated:2026-12-30T"), "wrong update window")
            else:
                rank = int(row["rank"])
                require(repo[rank] == project, "wrong rank for project")
                ranks.add(rank)
            key = (scope, project, query)
            require(query and key not in searches, "missing or repeated query")
            searches.add(key)
            ids = {int(n) for n in row["results"].split()}
            require(len(ids) == len(row["results"].split()) == int(row["returned"]) < 100, "query length")
            groups[scope].update((project, n) for n in ids)
    require(ranks == set(repo), "missing rank in open searches")
    require({p for s, p, q in searches if s == "updates"} == set(repo.values()), "missing project")
    windows = set()
    with (HERE / "airflow/queries.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            require(row["repository"] == repo[14] == repo[24], "wrong Airflow repository")
            require(row["scope"] == "open_pr" and int(row["limit"]) == 100, "wrong Airflow scope")
            key = ("airflow", repo[14], row["query"])
            require(key not in searches, "repeated Airflow query")
            searches.add(key)
            ids = {int(n) for n in row["results"].split()}
            require(len(ids) == len(row["results"].split()) == int(row["returned"]) < 100, "Airflow limit")
            groups["airflow"].update((repo[14], n) for n in ids)
            if row["query"].startswith("latest dag updated:"):
                require(not windows.intersection(ids), "repeated PR across disjoint windows")
                windows.update(ids)
    require(len(windows) == 124, "Airflow date windows changed")
    return groups, len(searches)


def derive():
    repo, selected, earlier = targets(QUEUE)
    with (HERE / "queries.csv").open(encoding="utf-8", newline="") as stream:
        first, kinds, _ = queries(repo, stream)
    groups, count = collect(repo)
    ids = set.union(*groups.values())
    rows = read_paths(FOLDER)
    for project, number, state, *_ in rows:
        if (project, number) in groups["open"] or (project, number) in groups["airflow"]:
            require(state == "open", "unexpected closed PR in open search")
    output, stats = matches(rows, ids, selected, earlier)
    merged = {(r[0], r[1]): r for r in read_paths(HERE)}
    merged.update({(r[0], r[1]): r for r in rows})
    _, combined = matches(merged.values(), ids | first, selected, earlier)
    totals = {
        "searches": count,
        "results_by_pass": {kind: len(values) for kind, values in groups.items()},
        "prs": len(ids),
        "additional_prs": len(ids - first),
        **stats,
        "combined": {"searches": count + sum(kinds.values()), "prs": len(ids | first), **combined},
    }
    return output, totals


def main():
    output, totals = derive()
    require((FOLDER / "matches.csv").read_bytes() == output.encode(), "extra matches changed")
    require(json.loads((FOLDER / "totals.json").read_bytes()) == totals, "extra totals changed")
    combined = totals["combined"]
    doc = (QUEUE / "UPSTREAM.md").read_text(encoding="utf-8")
    for name in ("searches", "prs", "selected", "shared"):
        require(f"{combined[name]:,}" in doc, f"missing combined {name} count")
    print(f"Checked {totals['prs']} additional search hits including {totals['additional_prs']} new PRs.")


if __name__ == "__main__":
    main()
