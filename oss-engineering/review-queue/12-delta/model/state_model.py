"""Bounded model of incremental deduplication and classified base-cache masking.

Python 3.10+. Inputs are already extracted keys and predicate outcomes. No Delta
engine calls. Keep the reference cache comparison for issue 4683 separate from
the comparison of the old and proposed incremental visitors.
"""

from collections import Counter
from itertools import product

# One active identity per path. P has no DV or one of two DV ids. Q shares
# an id with P so dropping either half of (path, dv_unique_id) is observable.
P, A, B, Q = ("p", None), ("p", "a"), ("p", "b"), ("q", "b")
KEYS = {"p": (P, A, B), "q": (Q,)}
KEEP, PRUNE, REMOVE, OTHER = "keep", "prune", "remove", "other"


def starts():
    """Each path is absent, visible, or present but already filtered at the base."""
    choices = [[None] + list(product(keys, (KEEP, PRUNE))) for keys in KEYS.values()]
    for selected in product(*choices):
        yield {item[0]: (item[1], 0) for item in selected if item is not None}


def extend(state, version):
    """A commit changes one path. Independently track its intended new snapshot."""
    yield (((None, OTHER),),), state
    for path, keys in KEYS.items():
        old = next((k for k in state if k[0] == path), None)
        rest = {k: value for k, value in state.items() if k != old}
        if old:
            yield (((old, REMOVE),),), rest
        for key, kind in product(keys, (KEEP, PRUNE)):
            target = {**rest, key: (kind, version)}
            add = (key, kind)
            if old is None or key == old:
                yield ((add,),), target
            else:
                # A replacement removes one identity and adds another. Exercise
                # both physical row orders and both possible batch boundaries.
                remove = (old, REMOVE)
                for first, second in [(remove, add), (add, remove)]:
                    yield ((first, second),), target
                    yield ((first,), (second,)), target


def histories(state, history=()):
    yield history, state
    if len(history) < 3:
        for commit, target in extend(state, len(history) + 1):
            yield from histories(target, history + (commit,))


def old(memo, key, kind):
    seen, live, removed = memo
    if key in seen:
        return False
    seen.add(key)
    if kind == KEEP:
        live.add(key)
    elif kind == REMOVE:
        removed.add(key)
    return kind == KEEP


def candidate(memo, key, kind):
    pruned, live, removed = memo
    if kind == REMOVE:
        if key not in live and key not in pruned:
            removed.add(key)
    elif kind == KEEP:
        if key not in removed and key not in pruned and key not in live:
            live.add(key)
            return True
    elif key not in live and key not in removed:
        pruned.add(key)
    return False


def replay(history, visit):
    """Read commits newest first, preserving the engine's batch and row order."""
    memo = set(), set(), set()
    emitted, selected = {}, []
    for version in range(len(history), 0, -1):
        for batch_id, batch in enumerate(history[version - 1]):
            bits = []
            for key, kind in batch:
                keep = kind != OTHER and visit(memo, key, kind)
                bits.append(keep)
                if keep:
                    assert key not in emitted
                    emitted[key] = version
            if any(bits):
                selected.append((version, batch_id, bits))
    extra, live, removed = memo
    pruned = extra - live - removed if visit is old else extra
    assert not (live & removed or live & pruned or removed & pruned)
    assert emitted.keys() == live
    return selected, emitted, removed, pruned


def chronological(history):
    """Forward overwrite by exact identity. No first-seen set or visitor transitions."""
    final = {}
    for version, commit in enumerate(history, 1):
        for batch in commit:
            for key, kind in batch:
                if kind != OTHER:
                    final[key] = kind, version
    adds = {key: version for key, (kind, version) in final.items() if kind == KEEP}
    removes = {key for key, (kind, _) in final.items() if kind == REMOVE}
    pruned = {key for key, (kind, _) in final.items() if kind == PRUNE}
    selected = []
    for version in range(len(history), 0, -1):
        for index, batch in enumerate(history[version - 1]):
            mask = [kind == KEEP and adds.get(key) == version for key, kind in batch]
            if any(mask):
                selected.append((version, index, mask))
    return selected, adds, removes, pruned


def visible(state):
    return {k: version for k, (kind, version) in state.items() if kind == KEEP}


def check(history, base, target):
    result = replay(history, candidate)
    assert replay(history, old) == result == chronological(history), (history, result)
    _, adds, removes, pruned = result
    # The iterator scans base keys. The closure probes the base for each live key.
    duplicate_adds = {k for k in base if k in adds}
    assert duplicate_adds == {k for k in adds if k in base}
    mask = removes | duplicate_adds
    cached = {k: v for k, v in base.items() if k not in mask}
    assert not cached.keys() & adds.keys()
    cached.update(adds)
    # A filtered cold listing is reconstructed from the independent target
    # snapshot, including any changes of DV identity, not from the replay mask.
    cold = visible(target)
    stale = base.keys() & pruned
    assert cached.keys() - cold.keys() == stale
    assert {k: v for k, v in cached.items() if k not in stale} == cold
    assert all(cached[k] == base[k] for k in stale)
    return stale


def witnesses():
    # Smallest example: P = (path p, no DV) is in the visible base at v0.
    # The only row in v1 is a re-add of this same key, now pruned.
    base = {P: 0}
    retag = (((P, PRUNE),),)
    empty, adds, removes, pruned = replay((retag,), candidate)
    assert empty == [] and adds == {} and removes == set() and pruned == {P}
    assert check((retag,), base, {P: (PRUNE, 1)}) == {P}

    # A replacement with a different DV still invalidates the original base key.
    replace = (((P, REMOVE), (A, PRUNE)),)
    assert not check((replace,), base, {A: (PRUNE, 1)})
    # If a later commit returns to the same identity, its pruned re-add hides
    # the earlier Remove for P. This is a second way to expose the masking gap.
    restore = (((A, REMOVE), (P, PRUNE)),)
    assert check((replace, restore), base, {P: (PRUNE, 2)}) == {P}


def main():
    if not __debug__:
        raise RuntimeError("enable Python assertions")
    stats = Counter()
    for initial in starts():
        base = visible(initial)
        stats["initial"] += 1
        for history, target in histories(initial):
            stale = check(history, base, target)
            stats["inputs"] += 1
            stats["split"] += any(len(commit) == 2 for commit in history)
            stats["stale"] += bool(stale)
            stats["stale_after_remove"] += any(
                kind == REMOVE and key in stale
                for commit in history
                for batch in commit
                for key, kind in batch
            )
    assert (stats["initial"], stats["inputs"], stats["split"]) == (21, 219556, 155856)
    assert stats["stale_after_remove"] > 0
    witnesses()
    print("Model only, depths 0 through 3, no Rust execution")
    print(
        f"base_states={stats['initial']} replay_inputs={stats['inputs']} split_replacements={stats['split']}"
    )
    print("original_vs_candidate_vs_chronological selection_and_summary_differences=0")
    print(
        f"both_visitors_stale_vs_filtered_target={stats['stale']} including_older_remove={stats['stale_after_remove']}"
    )
    print("stale_keys=visible_base_intersection_newest_pruned_adds")
    print(
        "witness: visible p@v0, same-key Add pruned at v1, removes={}, duplicate_adds={}"
    )
    print("modeled classified cache={p@v0}, filtered target={}")
    print(
        "distinct-DV replacement masks p@v0, pruned restoration of its original identity leaves p@v0"
    )


if __name__ == "__main__":
    main()
