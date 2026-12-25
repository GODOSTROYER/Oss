// How many EC2 API calls does termination polling cost, and what does each core requeue policy change?
// REAL code under test: aws/karpenter-provider-aws instance.DefaultProvider.Delete + pkg/batcher.
// SIMULATED: EC2 (in-memory, 100 ms/call, honours the instance-state-name filter like EC2 does), the arrival process, and
// karpenter-core's per-NodeClaim loop (Delete -> sleep(requeue) -> ... -> NotFound -> one more Delete from nodeclaim.lifecycle;
// that sequence was measured with the real reconcilers in ../core-callcount). Virtual time (testing/synctest) + fixed seeds.
package awsbatchersim

import (
	"context"
	"fmt"
	"math"
	"math/rand"
	"os"
	"sort"
	"sync"
	"testing"
	"testing/synctest"
	"time"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/service/ec2"
	ec2types "github.com/aws/aws-sdk-go-v2/service/ec2/types"
	"github.com/patrickmn/go-cache"

	sdk "github.com/aws/karpenter-provider-aws/pkg/aws"
	"github.com/aws/karpenter-provider-aws/pkg/batcher"
	"github.com/aws/karpenter-provider-aws/pkg/providers/instance"
	"sigs.k8s.io/karpenter/pkg/cloudprovider"
	coreoptions "sigs.k8s.io/karpenter/pkg/operator/options"
)

type fakeEC2 struct {
	sdk.EC2API                   // panics on anything unexpected
	mu                           sync.Mutex
	T                            func(id string) time.Duration
	termAt                       map[string]time.Time
	pending                      map[string]int
	batched, fallback, terminate int
}

func (f *fakeEC2) DescribeInstances(_ context.Context, in *ec2.DescribeInstancesInput, _ ...func(*ec2.Options)) (*ec2.DescribeInstancesOutput, error) {
	time.Sleep(100 * time.Millisecond)
	f.mu.Lock()
	defer f.mu.Unlock()
	isFallback := len(in.InstanceIds) == 1 && f.pending[in.InstanceIds[0]] > 0
	if isFallback {
		f.fallback++
		f.pending[in.InstanceIds[0]]--
	} else {
		f.batched++
	}
	out := &ec2.DescribeInstancesOutput{}
	seen := map[string]bool{}
	for _, id := range in.InstanceIds {
		if seen[id] {
			continue
		}
		seen[id] = true
		state := ec2types.InstanceStateNameRunning
		if at, ok := f.termAt[id]; ok {
			if time.Since(at) >= f.T(id) { // terminated: excluded by instanceStateFilter
				if !isFallback {
					f.pending[id]++
				}
				continue
			}
			state = ec2types.InstanceStateNameShuttingDown
		}
		out.Reservations = append(out.Reservations, ec2types.Reservation{Instances: []ec2types.Instance{{
			InstanceId: aws.String(id), InstanceType: "m5.large", State: &ec2types.InstanceState{Name: state},
			Placement: &ec2types.Placement{AvailabilityZone: aws.String("z")}, LaunchTime: aws.Time(time.Now()),
			ImageId: aws.String("ami"), PrivateDnsName: aws.String(id),
		}}})
	}
	return out, nil
}

func (f *fakeEC2) TerminateInstances(_ context.Context, in *ec2.TerminateInstancesInput, _ ...func(*ec2.Options)) (*ec2.TerminateInstancesOutput, error) {
	time.Sleep(100 * time.Millisecond)
	f.mu.Lock()
	defer f.mu.Unlock()
	f.terminate++
	out := &ec2.TerminateInstancesOutput{}
	for _, id := range in.InstanceIds {
		if _, ok := f.termAt[id]; !ok {
			f.termAt[id] = time.Now()
		}
		out.TerminatingInstances = append(out.TerminatingInstances, ec2types.InstanceStateChange{
			InstanceId: aws.String(id), CurrentState: &ec2types.InstanceState{Name: ec2types.InstanceStateNameShuttingDown}})
	}
	return out, nil
}

// policy returns the requeue delay given the 0-based poll index and the time since InstanceTerminating was set.
type policy struct {
	name string
	// wide > 0 models the provider-side alternative from the issue ("a longer batch window"): the REAL generic batcher
	// with IdleTimeout=wide, MaxTimeout=5s in front of DescribeInstances, and no per-ID fallback for missing IDs.
	wide time.Duration
	next func(i int, elapsed time.Duration) time.Duration
}

func clamp(d, lo, hi time.Duration) time.Duration { return min(max(d, lo), hi) }
func align(d, period time.Duration) time.Duration {
	// first multiple of period at or after now+d
	now := time.Now()
	at := now.Add(d).Truncate(period)
	for at.Before(now.Add(d)) {
		at = at.Add(period)
	}
	return at.Sub(now)
}

var policies = []policy{
	{"fixed 5s (main)", 0, func(int, time.Duration) time.Duration { return 5 * time.Second }},
	{"count backoff 5->30s", 0, func(i int, _ time.Duration) time.Duration {
		return clamp(time.Duration(float64(5*time.Second)*math.Pow(2, float64(min(i, 10)))), 5*time.Second, 30*time.Second)
	}},
	{"elapsed/4 in [5,30]s", 0, func(_ int, e time.Duration) time.Duration { return clamp(e/4, 5*time.Second, 30*time.Second) }},
	{"aligned 5s tick", 0, func(int, time.Duration) time.Duration { return max(align(0, 5*time.Second), time.Millisecond) }},
	{"aligned+elapsed/4", 0, func(_ int, e time.Duration) time.Duration {
		return max(align(clamp(e/4, 5*time.Second, 30*time.Second)-5*time.Second, 5*time.Second), time.Millisecond)
	}},
	{"fixed 5s, 1s/5s window", time.Second, func(int, time.Duration) time.Duration { return 5 * time.Second }},
}

func wideDelete(ctx context.Context, api *fakeEC2, idle time.Duration) func(context.Context, string) error {
	type in = ec2.DescribeInstancesInput
	type out = ec2.DescribeInstancesOutput
	b := batcher.NewBatcher(ctx, batcher.Options[in, out]{Name: "wide", IdleTimeout: idle, MaxTimeout: 5 * time.Second, MaxItems: 500,
		RequestHasher: batcher.OneBucketHasher[in],
		BatchExecutor: func(ctx context.Context, ins []*in) []batcher.Result[out] {
			agg := &in{}
			for _, i := range ins {
				agg.InstanceIds = append(agg.InstanceIds, i.InstanceIds...)
			}
			o, _ := api.DescribeInstances(ctx, agg)
			byID := map[string]ec2types.Reservation{}
			for _, r := range o.Reservations {
				byID[*r.Instances[0].InstanceId] = r
			}
			res := make([]batcher.Result[out], len(ins))
			for k, i := range ins {
				res[k].Output = &out{}
				if r, ok := byID[i.InstanceIds[0]]; ok {
					res[k].Output.Reservations = []ec2types.Reservation{r}
				}
			}
			return res
		}})
	term := batcher.NewTerminateInstancesBatcher(ctx, api)
	return func(ctx context.Context, id string) error {
		o := b.Add(ctx, &in{InstanceIds: []string{id}}).Output
		if len(o.Reservations) == 0 {
			return cloudprovider.NewNodeClaimNotFoundError(fmt.Errorf("gone"))
		}
		if o.Reservations[0].Instances[0].State.Name != ec2types.InstanceStateNameShuttingDown {
			_, err := term.TerminateInstances(ctx, &ec2.TerminateInstancesInput{InstanceIds: []string{id}})
			return err
		}
		return nil
	}
}

type result struct {
	polls, batched, fallback, terminate int
	lagMean, lagP95, lagMax             time.Duration
	minutes                             float64
}

func run(t *testing.T, p policy, n int, window, T time.Duration, skipSecondDelete bool, seed int64, burst int) (r result) {
	synctest.Test(t, func(t *testing.T) {
		ctx, cancel := context.WithCancel(coreoptions.ToContext(context.Background(), &coreoptions.Options{}))
		defer cancel()
		rng := rand.New(rand.NewSource(seed)) //nolint
		arrivals := make([]time.Duration, n)
		durations := map[string]time.Duration{}
		for i := range arrivals {
			arrivals[i] = time.Duration(rng.Int63n(int64(window)))
			if burst > 0 && i%burst > 0 { // a disruption command deletes `burst` nodes together; drains finish within 0-10 s
				arrivals[i] = arrivals[i-i%burst] + time.Duration(rng.Int63n(int64(10*time.Second)))
			}
			durations[id(i)] = time.Duration(float64(T) * (0.75 + 0.5*rng.Float64())) // T +-25 %
		}
		api := &fakeEC2{termAt: map[string]time.Time{}, pending: map[string]int{}, T: func(s string) time.Duration { return durations[s] }}
		prov := instance.NewDefaultProvider(ctx, "r", nil, api, nil, nil, nil, nil, nil, nil, cache.New(time.Hour, 0))
		del := prov.Delete
		if p.wide > 0 {
			del = wideDelete(ctx, api, p.wide)
		}
		var mu sync.Mutex
		var lags []time.Duration
		var wg sync.WaitGroup
		start := time.Now()
		for i := range n {
			wg.Go(func() {
				time.Sleep(arrivals[i])
				var since time.Time
				for k := 0; ; k++ {
					err := del(ctx, id(i))
					mu.Lock()
					r.polls++
					mu.Unlock()
					if cloudprovider.IsNodeClaimNotFoundError(err) {
						break
					}
					if err != nil {
						t.Errorf("delete: %v", err)
						return
					}
					if since.IsZero() {
						since = time.Now()
					}
					time.Sleep(p.next(k, time.Since(since)))
				}
				api.mu.Lock()
				lag := time.Since(api.termAt[id(i)]) - durations[id(i)]
				api.mu.Unlock()
				if !skipSecondDelete {
					time.Sleep(20 * time.Millisecond) // finalizer patch + watch event
					_ = del(ctx, id(i))
				}
				mu.Lock()
				defer mu.Unlock()
				lags = append(lags, lag)
				if !skipSecondDelete {
					r.polls++
				}
			})
		}
		wg.Wait()
		r.minutes = time.Since(start).Minutes()
		r.batched, r.fallback, r.terminate = api.batched, api.fallback, api.terminate
		sort.Slice(lags, func(a, b int) bool { return lags[a] < lags[b] })
		var sum time.Duration
		for _, l := range lags {
			sum += l
		}
		r.lagMean, r.lagP95, r.lagMax = sum/time.Duration(len(lags)), lags[len(lags)*95/100], lags[len(lags)-1]
	})
	return r
}

func id(i int) string { return fmt.Sprintf("i-%017x", i+1) }

func TestPolicies(t *testing.T) {
	os.Stdout.WriteString("rate = nodes removed/min over a 10 min window; counts are totals divided by nodes removed or by minutes of window\n")
	for _, sc := range []struct {
		rate int
		T    time.Duration
	}{{10, 60}, {100, 30}, {100, 60}, {100, 120}, {100, 300}, {500, 60}} {
		n := sc.rate * 10
		fmt.Printf("\n== %d nodes/min, instance termination %ds +-25%%, n=%d ==\n", sc.rate, int(sc.T), n)
		fmt.Printf("%-22s %11s %14s %14s %14s %10s | %8s %8s %8s\n", "policy", "Delete/node", "DI batched/min", "DI fallbk/min", "DI total/min", "TermInst/m", "lag mean", "p95", "max")
		for _, p := range policies {
			r := run(t, p, n, 10*time.Minute, sc.T*time.Second, false, 1, 0)
			fmt.Printf("%-22s %11.1f %14.1f %14.1f %14.1f %10.1f | %7.1fs %7.1fs %7.1fs\n", p.name, float64(r.polls)/float64(n),
				float64(r.batched)/10, float64(r.fallback)/10, float64(r.batched+r.fallback)/10, float64(r.terminate)/10,
				r.lagMean.Seconds(), r.lagP95.Seconds(), r.lagMax.Seconds())
		}
	}
	fmt.Println("\n== same, 100 nodes/min T=60s, without the second Delete from nodeclaim.lifecycle ==")
	for _, p := range policies {
		r := run(t, p, 1000, 10*time.Minute, 60*time.Second, true, 1, 0)
		fmt.Printf("%-22s DI batched/min %.1f fallback/min %.1f total/min %.1f\n", p.name, float64(r.batched)/10, float64(r.fallback)/10, float64(r.batched+r.fallback)/10)
	}
}

func TestSensitivity(t *testing.T) {
	fmt.Println("DI total/min (batched/min) at 100 nodes/min, T=60s, by seed; then bursts of 10 and 50 nodes")
	for _, p := range policies {
		fmt.Printf("%-24s", p.name)
		for _, c := range []struct {
			seed  int64
			burst int
		}{{1, 0}, {2, 0}, {3, 0}, {1, 10}, {1, 50}} {
			r := run(t, p, 1000, 10*time.Minute, 60*time.Second, false, c.seed, c.burst)
			fmt.Printf(" %6.1f (%5.1f)", float64(r.batched+r.fallback)/10, float64(r.batched)/10)
		}
		fmt.Println()
	}
}
