"""Reconcile public search IDs with saved PR filenames, without network access."""

import argparse
import csv
import gzip
import io
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUEUE = HERE.parent
SOURCES = {
    "pr": 25,
    "recent_pr": 30,
    "open_pr": 30,
    "open_followup": 100,
    "issue": 30,
    "commit": 18,
}
PR_KINDS = {"pr", "recent_pr", "open_pr", "open_followup"}


def require(value, message):
    if not value:
        raise ValueError(message)


def targets(queue):
    """Include earlier experiments so a narrowed patch cannot hide the original overlap."""
    manifest = json.loads((queue / "current.json").read_text(encoding="utf-8"))
    catalog = json.loads((queue / "catalog.json").read_text(encoding="utf-8"))
    repo = {}
    selected, prior = defaultdict(set), defaultdict(set)
    for item in manifest["ranks"]:
        rank = item["rank"]
        repo[rank] = manifest["sources"][item["source"]]["repo"]
        for patch in item["patches"]:
            for name in patch["before"]:
                selected[repo[rank], name].add(rank)
    require(set(repo) == set(range(1, 25)), "missing selection")
    for case in catalog:
        rank = int(case["folder"][:2])
        require(repo[rank] == case["repo"], "repository mismatch")
        for patch in case["patches"].values():
            for name in patch["before"]:
                prior[repo[rank], name].add(rank)
    # The inline V2 PR adds cases here, while the feedback adds a separate module.
    prior[repo[9], "tests/test_v2.py"].add(9)
    # The retained-row experiment is now feedback on the earlier PR 76706.
    for name in ("airflow-core/src/airflow/models/serialized_dag.py",
                 "airflow-core/tests/unit/models/test_serialized_dag.py"):
        prior[repo[24], name].add(24)
    return repo, selected, prior


def queries(repo, stream):
    ids, seen, kinds, ranks = set(), set(), Counter(), set()
    capped = 0
    for row in csv.DictReader(stream):
        rank = int(row["rank"])
        project, kind = row["repository"], row["scope"]
        require(project == repo[rank], "search in wrong project")
        limit, count = int(row["limit"]), int(row["returned"])
        require(0 <= count <= limit == SOURCES[kind], "result count outside limit")
        query = row["query"].strip()
        key = (rank, kind, query)
        require(query and key not in seen, "empty or repeated query")
        seen.add(key)
        kinds[kind] += 1
        hits = row["results"].split()
        require(len(set(hits)) == len(hits) == count, "missing or repeated search result")
        pattern = r"[a-f0-9]{40}" if kind == "commit" else r"[1-9][0-9]*"
        require(all(re.fullmatch(pattern, val) for val in hits), "invalid result ID")
        if kind in PR_KINDS:
            ids.update((project, int(n)) for n in hits)
            ranks.add(rank)
        capped += int(count == limit)
    require(ranks == set(repo), "missing PR search for a rank")
    require(set(kinds) == SOURCES.keys(), "missing search scope")
    return ids, kinds, capped


def rank_string(ranks):
    return " ".join(map(str, sorted(ranks)))


def matches(rows, ids, selected, prior):
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["repository", "number", "state", "revision", "selected_ranks",
                     "other_ranks", "changed_files", "shared_paths"])
    seen = set()
    counts = Counter()
    for project, number, state, sha, changed in rows:
        key = project, number
        require(key in ids and key not in seen, f"unexpected or repeated PR {key}")
        seen.add(key)
        require(state in {"open", "closed", "merged", "closed_unmerged"}, f"bad state {key}")
        require(changed and len(changed) == len(set(changed)), f"missing or repeated paths for {key}")
        counts["open" if state == "open" else "closed"] += 1
        counts["paths"] += len(changed)
        current, earlier, names = set(), set(), []
        for filename in changed:
            a = selected.get((project, filename), set())
            b = prior.get((project, filename), set())
            if a or b:
                current.update(a)
                earlier.update(b)
                names.append(filename)
        if not names:
            continue
        require(re.fullmatch(r"[a-f0-9]{40}", sha) and state != "closed", f"missing PR detail {key}")
        counts["shared"] += 1
        counts["shared_" + state] += 1
        if current:
            counts["selected"] += 1
            counts["selected_" + state] += 1
        writer.writerow([project, number, state, sha, rank_string(current), rank_string(earlier - current),
                         len(changed), " | ".join(sorted(names))])
    require(seen == ids, "missing filename lists")
    return output.getvalue(), counts


def references(doc, stream):
    statuses = {}
    for row in csv.DictReader(stream):
        url, state = row["link"], row["state"]
        match = re.fullmatch(r"https://github.com/[\w.-]+/[\w.-]+/(issues|pull)/\d+", url)
        require(match and url not in statuses, "bad URL or repeated reference")
        if match[1] == "issues":
            require(state in {"open", "closed"} and not row["head"], "invalid issue status")
            require(int(row["assignees"]) >= 0 and int(row["comments_checked"]) >= 0,
                    "negative issue count")
        else:
            require(state in {"open", "draft", "merged", "closed"}, "invalid PR status")
            require(re.fullmatch(r"[0-9a-f]{40}", row["head"]), "invalid PR revision")
        statuses[url] = state
    for caption, url in re.findall(
            r"\[([^\]]+)\]\((https://github.com/[\w.-]+/[\w.-]+/(?:issues|pull)/\d+)(?:#[^)]*)?\)", doc):
        require(url in statuses, f"missing status for {url}")
        if "/pull/" in url:
            state = statuses[url]
            expected = url.rsplit("/", 1)[1] + ("" if state == "open" else " " + state)
            require(caption == expected, f"PR label out of date for {url}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, help="write a new comparison CSV")
    args = parser.parse_args()
    repo, current, prior = targets(QUEUE)
    with (HERE / "queries.csv").open(encoding="utf-8", newline="") as stream:
        ids, kinds, capped = queries(repo, stream)
    payload = (HERE / "paths.json.gz").read_bytes()
    output, counts = matches(json.loads(gzip.decompress(payload)), ids, current, prior)
    scope = {"scopes": dict(kinds), "capped": capped, "prs": len(ids), **counts}
    if args.export:
        with args.export.open("xb") as handle:
            handle.write(output.encode())
    else:
        require((HERE / "matches.csv").read_bytes() == output.encode(), "filename overlap changed")
        require(json.loads((HERE / "totals.json").read_bytes()) == scope, "audit counts changed")
        doc = (QUEUE / "UPSTREAM.md").read_text(encoding="utf-8")
        with (HERE / "references.csv").open(encoding="utf-8", newline="") as stream:
            references(doc, stream)
        for label, value in [("Searches", sum(kinds.values())), ("PRs", len(ids)),
                             ("Open", counts["open"]), ("Closed", counts["closed"]),
                             ("Selected files", counts["selected"]), ("All tracked files", counts["shared"])]:
            require(f"| {label} | {value:,} |" in doc, f"{label} total missing from upstream notes")
        for n in range(1, 25):
            require(doc.count(f"| [{n} · ") == 1, f"missing upstream review for rank {n}")
    print(json.dumps(scope, sort_keys=True))


if __name__ == "__main__":
    main()
