# Termination polling across controller restarts

The [restart test](restart_test.go) calls Karpenter's actual Node termination and NodeClaim lifecycle reconcilers. Every pass gets a new controller, client, fake clock and provider. The fake client starts from JSON copies of the previous pass's Node and NodeClaim. This preserves Kubernetes timestamp precision and excludes in-memory scheduling history.

The [recorded results](results.log) cover ten scenarios per version. Ready Nodes start drained with volumes detached. Unregistered NodeClaims have no Node. Each scenario requires each pending resource to retain its finalizer, then checks removal after the provider reports the instance missing. For the Ready path a final lifecycle reconcile removes the NodeClaim after the Node disappears.

## Interrupted polling

Six scenarios per version use explicit reconcile times. On each path, start times are offset by zero, 750 ms or 999,999,999 ns within a second. The test includes two transient provider errors, a status write conflict after an accepted Delete and an extra reconcile three seconds after the first successful status write.

* Provider errors reached the caller without a successful poll result.
* A failed status update requested an immediate retry. Even after 60 seconds, the next successful retry requested a five-second delay because no successful transition had been stored.
* Once stored, the transition survived retries and restarts. At the 750 ms offset, 20 elapsed seconds gave a requested delay of 5.1875 seconds. Both controllers reached the 30-second cap.

## Timing boundary

Four other scenarios per version advance the fake clock by each returned `RequeueAfter`. The provider disappears exactly 150 seconds after the first Delete. The following observations matched the two no-event predictions in [the timing model](../timing.py).

| Start offset | Base cleanup lag | Revised cleanup lag | Ready Delete calls | Unregistered Delete calls |
| --- | ---: | ---: | ---: | ---: |
| 159 ms | 0 s | 29.998003400 s | 32 → 16 | 31 → 15 |
| 160 ms | 0 s | 0.002963866 s | 32 → 15 | 31 → 14 |

JSON storage rounds the transition down to a whole second. The two schedules reach opposite sides of the disappearance time, one just early enough to require another full interval. These are controlled examples with instant service and no queue contention. They do not estimate how often either outcome occurs.

Run `python3 -B check.py` to verify every saved delay, call count and cleanup lag against the timing rule without running Go.

## Replay

Use the [selected Karpenter revision](https://github.com/kubernetes-sigs/karpenter/tree/1d3c506231753c815f364bd1d4a0a522a4066b89) as `BASE` and a separate copy with [change.diff](../change.diff) as `AFTER`. The run used Go 1.27.5 on Linux amd64, one logical CPU, and the unchanged module dependencies from `go.mod` and `go.sum`. The module declares Go 1.26.12. No cluster or API server is required. Run in this directory.

```bash
set -eo pipefail
export GOWORK=off GOMAXPROCS=1
probe="$PWD/restart_test.go"
for side in base after; do
    tree=$BASE
    if [[ $side == after ]]; then tree=$AFTER; fi
    (cd "$tree" && POLL_VERSION=$side go test -mod=readonly -count=1 -v \
        -run '^TestPollRestart$' "$probe")
done | grep -E '^(RESTART|TIMER) ' | diff -u results.log -
```

The selected revision passed all [13 focused utility cases](interval.log). The separate [original controller replay](../replay.py) reproduced all 60 [saved comparisons](../counts.json) byte for byte on the selected revision. Recheck both with the following commands. The earlier local Kubernetes server tests in the [parent review](../README.md) belong to its original revision.

```bash
(cd "$AFTER" && go test -mod=readonly -count=1 -v \
    -run '^TestInstanceTerminationPollInterval' ./pkg/utils/nodeclaim)
scratch=$(mktemp -d)
python3 -B ../replay.py "$BASE" "$AFTER" --output "$scratch/counts.json"
cmp ../counts.json "$scratch/counts.json"
```
