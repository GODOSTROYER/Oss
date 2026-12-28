# Ballista · measure pipelined shuffle fan-out under backpressure

**Paused handoff · rank 15 · 28 December 2026**

[Queue status](../HANDOFF.md) · [Candidate patch](change.diff) · [Saved logs](checks.zip)

Upstream base [1cbfa362ad19687112d5c57f682ffda30b5c555f](https://github.com/apache/datafusion-ballista/tree/1cbfa362ad19687112d5c57f682ffda30b5c555f).

## Evidence at the pause

This patch extends `shuffle_bench` and adds a pipelined regression test. The Rust build stopped in dependencies. Neither a successful build nor a throughput result is recorded. The [fixture generator](fixtures.py) was exercised using PyArrow 27.0.0. All 64 row groups across four files were checked, totaling 524,288 rows.

The contribution supplies a way to evaluate issue 2674. The proposed production writer redesign remains open.

## Remaining work

Finish the build and run the skewed exchange test. Check all input tasks participate and compare delivered totals, per-partition counts, the partial final batch and behavior with a delayed consumer. For 16 outputs and the pinned DataFusion 56 on x86-64, output zero should receive 32,767, 278,527 and 524,288 rows respectively for columns 0, 1 and 2. A total row count alone can miss a dropped and duplicated row. Agree on scope before changing the production writer.

## Resume

Use the [checkout instructions](../README.md#replay) first. Use Rust 1.101.0, protoc and PyArrow. These commands are the pending functional replay. Use optimized builds on an idle host for any later timing study.

```bash
python3 "$CASE/fixtures.py" "$OUT/keys"
cd "$AFTER"
cargo build --locked -p ballista-benchmarks --bin shuffle_bench
cargo test --locked -p ballista-core skewed_hash_exchange_flushes_every_input_after_backpressure
for column in 0 1 2; do
  target/debug/shuffle_bench --input "$OUT/keys" --writer pipelined --inputs 4 --partitions 16 --hash-columns "$column" --queue-capacity 1 --consumer-delay-ms 2
done
```

## Draft status

This is an AI-assisted working copy for owner review. No upstream submission was made.
