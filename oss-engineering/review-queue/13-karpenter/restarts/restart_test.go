// Run this external test from a clean or patched Karpenter module.
// Restore the objects from JSON and build fresh controllers on every pass.
package restart

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"slices"
	"testing"
	"time"

	"github.com/awslabs/operatorpkg/status"
	corev1 "k8s.io/api/core/v1"
	storagev1 "k8s.io/api/storage/v1"
	apierrors "k8s.io/apimachinery/pkg/api/errors"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/runtime/schema"
	"k8s.io/client-go/kubernetes/scheme"
	clock "k8s.io/utils/clock/testing"
	"sigs.k8s.io/controller-runtime/pkg/client"
	fakecr "sigs.k8s.io/controller-runtime/pkg/client/fake"
	"sigs.k8s.io/controller-runtime/pkg/client/interceptor"
	"sigs.k8s.io/controller-runtime/pkg/log"
	"sigs.k8s.io/controller-runtime/pkg/reconcile"

	v1 "sigs.k8s.io/karpenter/pkg/apis/v1"
	"sigs.k8s.io/karpenter/pkg/cloudprovider"
	"sigs.k8s.io/karpenter/pkg/cloudprovider/fake"
	"sigs.k8s.io/karpenter/pkg/controllers/node/termination"
	"sigs.k8s.io/karpenter/pkg/controllers/node/termination/terminator"
	"sigs.k8s.io/karpenter/pkg/controllers/nodeclaim/lifecycle"
	"sigs.k8s.io/karpenter/pkg/operator/logging"
	"sigs.k8s.io/karpenter/pkg/operator/options"
	"sigs.k8s.io/karpenter/pkg/state/nodepoolhealth"
	"sigs.k8s.io/karpenter/pkg/test"
)

type provider struct {
	*fake.CloudProvider
	reply   error
	deletes int
}

func (p *provider) Delete(context.Context, *v1.NodeClaim) error {
	p.deletes++
	return p.reply
}

func persist[T any](t *testing.T, object *T) *T {
	t.Helper()
	data, err := json.Marshal(object)
	if err != nil {
		t.Fatal(err)
	}
	next := new(T)
	if err = json.Unmarshal(data, next); err != nil {
		t.Fatal(err)
	}
	return next
}

func TestPollRestart(t *testing.T) {
	mode := os.Getenv("POLL_VERSION")
	if mode != "base" && mode != "after" {
		t.Fatal("set POLL_VERSION to base or after")
	}
	log.SetLogger(logging.NopLogger)
	for _, path := range []string{"ready", "unregistered"} {
		for _, offset := range []time.Duration{0, 750 * time.Millisecond, time.Second - time.Nanosecond} {
			t.Run(fmt.Sprintf("%s/%d", path, offset), func(t *testing.T) { exercise(t, mode, path, offset, false) })
		}
		for _, offset := range []time.Duration{159 * time.Millisecond, 160 * time.Millisecond} {
			t.Run(fmt.Sprintf("%s/timer/%d", path, offset), func(t *testing.T) { exercise(t, mode, path, offset, true) })
		}
	}
}

func exercise(t *testing.T, mode, path string, offset time.Duration, timer bool) {
	ctx := options.ToContext(context.Background(), test.Options())
	start := time.Unix(1780000000, 0).UTC().Add(offset)
	deleted := metav1.NewTime(start.Add(-2 * time.Hour))
	claim, node := test.NodeClaimAndNode(v1.NodeClaim{ObjectMeta: metav1.ObjectMeta{Finalizers: []string{v1.TerminationFinalizer}}})
	claim.UID = "restart"
	claim.DeletionTimestamp = &deleted
	if path == "ready" {
		claim.StatusConditions().SetTrue(v1.ConditionTypeRegistered)
		claim.StatusConditions().SetTrue(v1.ConditionTypeDrained)
		claim.StatusConditions().SetTrue(v1.ConditionTypeVolumesDetached)
		node.Finalizers = []string{v1.TerminationFinalizer}
		node.DeletionTimestamp = &deleted
		node.Status.Conditions = []corev1.NodeCondition{{Type: corev1.NodeReady, Status: corev1.ConditionTrue}}
	} else {
		node = nil
	}

	transient := errors.New("temporary provider failure")
	gone := cloudprovider.NewNodeClaimNotFoundError(errors.New("instance gone"))
	type step struct {
		seconds  int
		reply    error
		conflict bool
		// Base delay is always 5s on success. After JSON storage the start
		// is rounded down to a whole second, so offset counts toward age.
		adaptive time.Duration
	}
	floor, cap := 5*time.Second, 30*time.Second
	steps := []step{
		{-90, transient, false, 0},
		{-60, nil, true, 0}, // Delete accepted but status could not be saved
		{0, nil, false, floor},
		{3, nil, false, floor}, // extra reconcile before the requested delay
		{19, nil, false, floor},
		{20, nil, false, 5*time.Second + offset/4},
		{65, transient, false, 0},
		{70, nil, false, 17500*time.Millisecond + offset/4},
		{119, nil, false, 29750*time.Millisecond + offset/4},
		{120, nil, false, cap},
		{220, nil, false, cap},
		{300, gone, false, 0},
	}
	if node != nil {
		steps = append(steps, step{301, gone, false, 0})
	}
	const finish = 150 * time.Second
	if timer {
		// Advance by the controller's own requested delay in these runs.
		// A 40-pass budget leaves headroom for 30 fixed intervals and cleanup.
		steps = make([]step, 40)
	}
	var elapsed time.Duration
	var delays []time.Duration
	calls := 0
	for i, s := range steps {
		now := start.Add(time.Duration(s.seconds) * time.Second)
		if timer {
			now = start.Add(elapsed)
			if elapsed >= finish {
				s.reply = gone
			}
		}
		final := s.reply == gone && node == nil
		clk := clock.NewFakeClock(now)
		claim = persist(t, claim)
		objects := []client.Object{claim}
		if node != nil {
			node = persist(t, node)
			objects = append(objects, node)
		}
		b := fakecr.NewClientBuilder().WithScheme(scheme.Scheme).WithObjects(objects...).
			WithStatusSubresource(&v1.NodeClaim{}, &corev1.Node{}).
			WithIndex(&corev1.Node{}, "spec.providerID", func(o client.Object) []string { return []string{o.(*corev1.Node).Spec.ProviderID} }).
			WithIndex(&v1.NodeClaim{}, "status.providerID", func(o client.Object) []string { return []string{o.(*v1.NodeClaim).Status.ProviderID} }).
			WithIndex(&corev1.Pod{}, "spec.nodeName", func(o client.Object) []string { return []string{o.(*corev1.Pod).Spec.NodeName} }).
			WithIndex(&storagev1.VolumeAttachment{}, "spec.nodeName", func(o client.Object) []string { return []string{o.(*storagev1.VolumeAttachment).Spec.NodeName} })
		conflicts := 0
		if s.conflict {
			b.WithInterceptorFuncs(interceptor.Funcs{
				SubResourcePatch: func(_ context.Context, _ client.Client, sub string, obj client.Object, _ client.Patch, _ ...client.SubResourcePatchOption) error {
					if _, ok := obj.(*v1.NodeClaim); !ok || sub != "status" {
						t.Fatal("unexpected status request")
					}
					conflicts++
					return apierrors.NewConflict(schema.GroupResource{Resource: "nodeclaims"}, obj.GetName(), errors.New("stale version"))
				},
			})
		}
		c := b.Build()
		cp := &provider{CloudProvider: fake.NewCloudProvider(), reply: s.reply}
		recorder := test.NewEventRecorder()
		var res reconcile.Result
		var err error
		if node != nil {
			queue := terminator.NewQueue(clk, c, recorder)
			ctl := termination.NewController(clk, c, cp, terminator.NewTerminator(clk, c, queue, recorder), recorder)
			res, err = ctl.Reconcile(ctx, node.DeepCopy())
		} else {
			ctl := lifecycle.NewController(clk, c, cp, recorder, nil, nodepoolhealth.NewState(), nil)
			res, err = ctl.Reconcile(ctx, claim.DeepCopy())
		}
		want := s.adaptive
		if timer && s.reply == nil {
			if res.RequeueAfter < floor || res.RequeueAfter > cap {
				t.Fatalf("step %d invalid delay %v", i, res.RequeueAfter)
			}
			want = res.RequeueAfter
			elapsed += res.RequeueAfter
		}
		if mode == "base" && want > 0 {
			want = floor
		}
		if cp.deletes != 1 || res.Requeue != s.conflict || res.RequeueAfter != want || (s.conflict && conflicts != 1) {
			t.Fatalf("step %d got Delete=%d conflicts=%d result=%+v err=%v want conflict=%v delay=%v", i, cp.deletes, conflicts, res, err, s.conflict, want)
		}
		if s.reply == transient {
			if !errors.Is(err, transient) {
				t.Fatalf("step %d lost retryable error: %v", i, err)
			}
		} else if err != nil {
			t.Fatalf("step %d unexpected error: %v", i, err)
		}
		if want > 0 {
			delays = append(delays, res.RequeueAfter)
		}
		reload := func(old, current client.Object, removed bool) {
			t.Helper()
			err := c.Get(ctx, client.ObjectKeyFromObject(old), current)
			if removed {
				if !apierrors.IsNotFound(err) {
					t.Fatalf("step %d expected removal of %T: %v", i, old, err)
				}
			} else if err != nil || !slices.Contains(current.GetFinalizers(), v1.TerminationFinalizer) {
				t.Fatalf("step %d lost pending %T or its finalizer: %v", i, old, err)
			}
		}
		next := &v1.NodeClaim{}
		reload(claim, next, final)
		if final {
			calls = i + 1
			break
		}
		claim = persist(t, next)
		if node != nil {
			nextNode := &corev1.Node{}
			reload(node, nextNode, s.reply == gone)
			node = nextNode
			if s.reply == gone {
				node = nil
			}
		}
		condition := claim.StatusConditions(status.WithObservedOnly()).Get(v1.ConditionTypeInstanceTerminating)
		if now.Before(start) {
			if condition.IsTrue() {
				t.Fatalf("step %d recorded failed or conflicted start", i)
			}
		} else if !condition.IsTrue() || !condition.LastTransitionTime.Time.Equal(start.Truncate(time.Second)) {
			t.Fatalf("step %d lost first persisted transition: %+v", i, condition)
		}
	}
	if calls == 0 {
		t.Fatal("never observed finalizer cleanup")
	}
	if timer {
		// Independent expectations in timing.py for the two sides of the boundary.
		var lag time.Duration
		if mode == "after" {
			lag = 29_998_003_400
			if offset == 160*time.Millisecond {
				lag = 2_963_866
			}
		}
		if elapsed-finish != lag {
			t.Fatalf("got lag %v, want %v", elapsed-finish, lag)
		}
		fmt.Printf("TIMER %s %s offset=%v calls=%d lag_ns=%d\n", mode, path, offset, calls, lag)
	} else {
		fmt.Printf("RESTART %s %s offset=%v calls=%d delays=%v\n", mode, path, offset, calls, delays)
	}
}
