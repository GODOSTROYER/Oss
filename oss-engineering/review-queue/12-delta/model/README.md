# Incremental scan model and pruned re-adds

Run `python3 state_model.py` with Python 3.10 or newer. The [model](state_model.py) takes already extracted `(path, dv_unique_id)` keys and per-Add keep/prune decisions. Its results describe two Python implementations of the visitor logic. They do not constitute a Rust engine run or predict a production incidence rate.

## Smallest example for issue 4683

Start with a visible cached entry for path `p`, without a deletion vector, at version 0. The only action in version 1 is an Add with that same key. Assume its updated statistics cause the predicate to prune it. Both visitor models remember the key to suppress older actions. Neither emits an Add or reports a Remove. The key is absent from `live_adds` and thus also from `duplicate_adds`.

The pinned [classified summary documentation](https://github.com/delta-io/delta-kernel-rs/blob/bfa35448832c3a2abc28e0b7d4ade4a26caee4e7/kernel/src/incremental_scan/mod.rs#L572-L594) tells consumers to mask the base with `removes ∪ duplicate_adds` and append streamed Adds. Both sets are empty here. Applying that recipe leaves the old entry in the modeled cache. An independently filtered target snapshot omits it. The [existing integration test](https://github.com/delta-io/delta-kernel-rs/blob/bfa35448832c3a2abc28e0b7d4ade4a26caee4e7/kernel/tests/incremental_scan.rs#L1935-L1979) explicitly expects the pruned key to be absent from the duplicate set.

[Predicate documentation](https://github.com/delta-io/delta-kernel-rs/blob/bfa35448832c3a2abc28e0b7d4ade4a26caee4e7/kernel/src/incremental_scan/mod.rs#L47-L61) separately requires filtering again at read time. That does not supply a missing cache invalidation. The sharing change preserves the existing classification. Discuss filtered cache reconciliation separately under [issue 4683](https://github.com/delta-io/delta-kernel-rs/issues/4683). This model alone establishes no wrong query result.

A replacement that removes the original identity and adds a different, pruned deletion vector still masks the old entry. If a later pruned Add restores the original identity, its earlier Remove is suppressed and the same masking gap can recur.

## Bounded comparison

The 21 base states cover two paths, one with three possible identities. Each path can be absent, visible or already filtered. Up to three commits change at most one path apiece. The generator includes ignored rows, removals, metadata refreshes, and replacements in either row order, together or split across batches.

Across 219,556 replay inputs, including 155,856 with a split replacement, both visitors matched a forward overwrite model on selected row positions, version tags and key sets. The candidate partitions the old seen set into disjoint live, removed and pruned keys. Only a fresh live insertion selects a row.

In 24,278 inputs the two modeled caches retained a stale key, including 15,824 with an older Remove for a stale key. In every input the extra keys were exactly the intersection of visible base keys and keys whose newest in-range action was a pruned Add. The model does not parse deletion vectors, evaluate expressions, track log errors or compare tracing.

## Source review

At the pinned revision the file-action extractor, deletion-vector normalization, predicate resolution and both forms of classified summaries retain their method bodies. Data skipping still evaluates before row visitation. The incremental visitor no longer calls the old seen-set helper, so it loses that helper's per-key trace messages. The standard scan continues to use the helper.
