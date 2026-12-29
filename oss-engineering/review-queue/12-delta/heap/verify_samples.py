"""Verify the ten expected counters and six alternating pairs in a saved Delta run."""

import json
import math
import sys
from pathlib import Path


def unique(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return values


def middle(values):
    ordered = sorted(values)
    return (ordered[2] + ordered[3]) / 2


def main(filename):
    run = json.loads(Path(filename).read_text(), object_pairs_hook=unique)
    metrics = [f"{case}_{metric}"
               for case in ("append", "pruned", "mixed_pruned", "dv", "retag")
               for metric in ("live_bytes", "allocation_calls")]
    rows = run["rows"]
    assert len(rows) == 6 and set(run["summary"]) == set(metrics)
    for i, row in enumerate(rows):
        assert list(row) == (["after", "base"] if i % 2 else ["base", "after"])
        for sample in row.values():
            assert set(sample) == set(metrics)
            for v in sample.values():
                assert type(v) in (float, int) and math.isfinite(v) and int(v) == v and v > 0
    print("metric base_median after_median median_paired_change min_change max_change higher")
    for metric in metrics:
        before = [r["base"][metric] for r in rows]
        after = [r["after"][metric] for r in rows]
        ratios = [a / b for a, b in zip(after, before, strict=True)]
        higher = sum(a > b for a, b in zip(after, before, strict=True))
        computed = dict(base=middle(before), after=middle(after), ratio=middle(ratios),
                        min=min(ratios), max=max(ratios), higher=higher)
        assert run["summary"][metric] == computed, metric
        print(metric, middle(before), middle(after), f"{middle(ratios) - 1:+.3%}",
              f"{min(ratios) - 1:+.3%}", f"{max(ratios) - 1:+.3%}", higher)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run with Python assertions enabled")
    main(sys.argv[1])
