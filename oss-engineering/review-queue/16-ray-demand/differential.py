"""Compare two Ray v1 scheduler files on directed cases and seeded inputs."""

import argparse
import importlib.util
import random
from collections import Counter
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple
from unittest.mock import patch

from ray.autoscaler._private.node_provider_availability_tracker import (
    NodeAvailabilitySummary,
)

import ray

IMPLICIT = ray._raylet.IMPLICIT_RESOURCE_PREFIX + "test"


class Case(NamedTuple):
    types: dict
    existing: dict
    head: str
    limit: int
    demands: list
    nodes: list
    strict: bool


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def directed():
    # A smaller node wins the partial tail. Exercise head allowance and
    # type caps, then check exact identities of the unplaced suffix.
    types = {
        "large": {"resources": {"CPU": 4}, "max_workers": 5},
        "small": {"resources": {"CPU": 2}, "max_workers": 10},
    }
    cpu = [{"CPU": 1} for _ in range(15)]
    nodes = [{"CPU": 1}, {"GPU": 4}, {"CPU": 0}, {"CPU": 4}]
    yield Case(types, {}, "head", 8, cpu, nodes, False)
    yield Case(types, {"large": 4}, "large", 4, cpu, nodes, False)
    yield Case(types, {}, "head", 8, cpu, nodes, True)
    mixed = [{"CPU": 1}, {"GPU": 2}, {"CPU": 1}, {"GPU": 2}, {"GPU": 2}]
    yield Case(types, {}, "head", 8, mixed, nodes, False)
    yield Case(types, {}, "head", 8, [{IMPLICIT: 0.5} for _ in range(21)], nodes, False)
    yield Case(types, {}, "head", 8, [{"GPU": 0} for _ in range(12)], nodes, False)
    yield Case(types, {}, "head", 8, [{} for _ in range(12)], nodes, False)
    # Equal dicts can have different sort keys due to summation order.
    shape = {"memory": 2**53, "CPU": 1, "GPU": 0.5}
    tied = {t: {"resources": shape.copy(), "max_workers": 2} for t in ("a", "z")}
    reordered = [dict(list(shape.items())[::step]) for step in (1, -1) * 5]
    yield Case(tied, {}, "head", 3, reordered, [shape, {}], False)
    # Numerically equal demands can round differently at subtraction.
    capacity = 2**53 + 1
    amount = capacity // 3
    large = {"c": {"resources": {"CPU": capacity}, "max_workers": 4}}
    numbers = [{"CPU": kind(amount)} for kind in (int, int, int, float, float, float)]
    yield Case(large, {}, "head", 2, numbers, [{"CPU": capacity}], False)


def generate(rng, i):
    def shape():
        bundle = {"CPU": rng.choice([0, 0.1, 0.3, 0.5, 1, 2, 3, 5])}
        if rng.random() < 0.25:
            bundle["GPU"] = rng.choice([0, 0.05, 0.25, 1])
        if rng.random() < 0.3:
            bundle["memory"] = rng.choice([0, 1, 3, 7])
        if rng.random() < 0.1:
            bundle[IMPLICIT] = rng.choice([0.25, 0.5, 1])
        return bundle

    def resources():
        if rng.random() < 0.1:
            return {}
        node = {"CPU": rng.choice([0, 0.5, 1, 2, 3, 4, 8, 16])}
        if rng.random() < 0.4:
            node["GPU"] = rng.choice([0, 1, 4])
        if rng.random() < 0.5:
            node["memory"] = rng.choice([4, 10, 64])
        return node

    types = {
        f"t{j}": {
            "resources": resources(),
            "max_workers": rng.choice([0, 1, 3, 8, 100]),
        }
        for j in range(rng.randint(1, 5))
    }
    if i % 2 == 0:
        types["worker"] = {
            "resources": {"CPU": 6, "GPU": 2, "memory": 16},
            "max_workers": 20,
        }
    existing = {t: rng.randint(0, 3) for t in types if rng.random() < 0.5}
    shapes = [shape() for _ in range(1 if i % 3 else rng.randint(2, 5))]
    demands = [rng.choice(shapes).copy() for _ in range(rng.randint(0, 60))]
    nodes = [resources() for _ in range(rng.randint(0, 12))]
    return Case(
        types,
        existing,
        rng.choice(list(types)),
        rng.choice([0, 1, 5, 20, 100]),
        demands,
        nodes,
        i % 5 == 0,
    )


class LengthSensitive(partial):
    """A subclass may wrap the built-in function yet still depend on every call."""

    def __call__(self, node, demands, name):
        score = super().__call__(node, demands, name)
        if score is None or len(demands) == 2:
            return None
        return ((len(demands) + ord(name[-1])) % 3, score)


def observe(module, case):
    # Equal but distinct demand dictionaries must survive as the same objects.
    positions = {id(d): i for i, d in enumerate(case.demands)}
    names = {id(value["resources"]): name for name, value in case.types.items()}

    def indices(demands):
        return tuple(positions[id(d)] for d in demands)

    packed = []
    for strict in (False, True):
        residual, remaining = module.get_bin_pack_residual(
            case.nodes, case.demands, strict
        )
        # repr preserves order, numeric types and signed zero.
        packed.append((indices(residual), repr(remaining)))
    trace = []
    original = module._resource_based_utilization_scorer

    def recorded(node, demands, **kwargs):
        result = original(node, demands, **kwargs)
        trace.append((names[id(node)], indices(demands), result))
        return result

    def launch(scorer):
        warnings = []
        trace.clear()
        with patch.object(module, "logger", SimpleNamespace(warning=warnings.append)):
            added, residual = module.get_nodes_for(
                case.types,
                case.existing,
                case.head,
                case.limit,
                case.demands,
                scorer,
                case.strict,
            )
        return (tuple(added.items()), indices(residual), warnings), tuple(trace)

    def plugin(node, demands, name, **kwargs):
        score = module._default_utilization_scorer(node, demands, name, **kwargs)
        return score if len(demands) > 2 else None

    kwargs = {"node_availability_summary": NodeAvailabilitySummary({})}
    with patch.object(module, "_resource_based_utilization_scorer", recorded):
        normal, scores = launch(partial(module._default_utilization_scorer, **kwargs))
        custom = (
            launch(partial(plugin, **kwargs)),
            launch(LengthSensitive(module._default_utilization_scorer, **kwargs)),
        )
    return packed, normal, scores, custom


def check(base, after, case, counts):
    before = repr(case), tuple(map(id, case.demands))
    left = observe(base, case)
    assert before == (repr(case), tuple(map(id, case.demands)))
    right = observe(after, case)
    assert before == (repr(case), tuple(map(id, case.demands)))
    for index, label in (
        (0, "packing"),
        (1, "launches"),
        (3, "custom scorer and calls"),
    ):
        assert left[index] == right[index], (label, left[index], right[index])
    # Built-in batching can skip complete scoring rounds. Every remaining
    # call must have the same node, ordered arguments and score in sequence.
    calls = iter(left[2])
    assert all(call in calls for call in right[2]), (left[2], right[2])

    # Mixed inputs can leave a homogeneous tail after an ordinary round.
    # Compare every genuinely mixed round, including numeric representation.
    def unbatchable(call):
        demands = [case.demands[i] for i in call[1]]
        return case.strict or any(
            d != demands[0]
            or any(type(v) is not type(demands[0][k]) for k, v in d.items())
            for d in demands
        )

    assert list(filter(unbatchable, left[2])) == list(filter(unbatchable, right[2]))
    counts["cases"] += 1
    counts["strict"] += case.strict
    counts["launching"] += bool(left[1][0])
    counts["warnings"] += len(left[1][2])
    counts["shorter_traces"] += len(right[2]) < len(left[2])
    counts["custom_calls"] += sum(len(trace) for _, trace in left[3])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--cases", type=int, default=4000)
    parser.add_argument("--seed", type=int, default=63812)
    args = parser.parse_args()
    if not __debug__ or args.cases < 1:
        parser.error("Use a positive case count with Python assertions enabled")
    base = load("baseline_scheduler", args.base)
    after = load("candidate_scheduler", args.after)
    print(f"Ray {ray.__commit__} seed={args.seed} random={args.cases}")
    rng = random.Random(args.seed)
    counts = Counter()
    for label, inputs in (
        ("directed", directed()),
        ("random", (generate(rng, i) for i in range(args.cases))),
    ):
        for i, case in enumerate(inputs):
            try:
                check(base, after, case, counts)
            except Exception as exc:
                raise AssertionError(f"{label} case {i}: {case!r}") from exc
    print("matched", *(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    main()
