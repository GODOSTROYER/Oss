// Counts cloud-provider calls issued by the REAL node.termination and nodeclaim.lifecycle reconcilers
// for one deleted NodeClaim whose instance takes T seconds to disappear. No envtest, no cluster:
// controller-runtime fake client + testing/synctest virtual time (so results are deterministic).
package corecallcount

import (
	"context"
	"fmt"
	"testing"
	"testing/synctest"
	"time"

	corev1 "k8s.io/api/core/v1"
	storagev1 "k8s.io/api/storage/v1"
	apierrors "k8s.io/apimachinery/pkg/api/errors"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/client-go/kubernetes/scheme"
	"k8s.io/utils/clock"
	"sigs.k8s.io/controller-runtime/pkg/client"
	fakecr "sigs.k8s.io/controller-runtime/pkg/client/fake"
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

// asyncProvider behaves like a cloud whose Delete is asynchronous (AWS): Delete returns nil until the
// instance is really gone, T after the first Delete, and NodeClaimNotFound afterwards.
type asyncProvider struct {
	*fake.CloudProvider
	T        time.Duration
	started  time.Time
	del, get int
	nfDel    int
	firstNF  time.Time
}

func (p *asyncProvider) gone() bool { return !p.started.IsZero() && time.Since(p.started) >= p.T }
func (p *asyncProvider) Delete(_ context.Context, _ *v1.NodeClaim) error {
	p.del++
	if p.started.IsZero() {
		p.started = time.Now()
	}
	if p.gone() {
		p.nfDel++
		if p.firstNF.IsZero() {
			p.firstNF = time.Now()
		}
		return cloudprovider.NewNodeClaimNotFoundError(fmt.Errorf("gone"))
	}
	return nil
}
func (p *asyncProvider) Get(_ context.Context, _ string) (*v1.NodeClaim, error) {
	p.get++
	if p.gone() {
		return nil, cloudprovider.NewNodeClaimNotFoundError(fmt.Errorf("gone"))
	}
	return &v1.NodeClaim{}, nil
}

type row struct {
	del, get, nfDel, reconciles int
	lag                         time.Duration
}

func run(t *testing.T, T time.Duration, registered, notReadyAfterTerminate bool) (r row) {
	// Built outside the bubble: go-cache janitor goroutines started by the constructors must not be bubbled.
	log.SetLogger(logging.NopLogger)
	ctx := options.ToContext(context.Background(), test.Options())
	nc, node := test.NodeClaimAndNode(v1.NodeClaim{ObjectMeta: metav1.ObjectMeta{Finalizers: []string{v1.TerminationFinalizer}}})
	nc.UID = "u1"
	if registered {
		nc.StatusConditions().SetTrue(v1.ConditionTypeRegistered)
	}
	node.Finalizers = []string{v1.TerminationFinalizer}
	node.Status.Conditions = []corev1.NodeCondition{{Type: corev1.NodeReady, Status: corev1.ConditionTrue}}
	objs := []client.Object{nc}
	if registered {
		objs = append(objs, node)
	}
	c := fakecr.NewClientBuilder().WithScheme(scheme.Scheme).WithObjects(objs...).
		WithStatusSubresource(&v1.NodeClaim{}, &corev1.Node{}).
		WithIndex(&corev1.Node{}, "spec.providerID", func(o client.Object) []string { return []string{o.(*corev1.Node).Spec.ProviderID} }).
		WithIndex(&corev1.Pod{}, "spec.nodeName", func(o client.Object) []string { return []string{o.(*corev1.Pod).Spec.NodeName} }).
		WithIndex(&storagev1.VolumeAttachment{}, "spec.nodeName", func(o client.Object) []string { return []string{o.(*storagev1.VolumeAttachment).Spec.NodeName} }).
		WithIndex(&v1.NodeClaim{}, "status.providerID", func(o client.Object) []string { return []string{o.(*v1.NodeClaim).Status.ProviderID} }).
		Build()
	clk := clock.RealClock{} // virtual inside the synctest bubble
	cp := &asyncProvider{CloudProvider: fake.NewCloudProvider(), T: T}
	rec := test.NewEventRecorder()
	term := termination.NewController(clk, c, cp, terminator.NewTerminator(clk, c, terminator.NewQueue(clk, c, rec), rec), rec)
	life := lifecycle.NewController(clk, c, cp, rec, nil, nodepoolhealth.NewState(), nil)

	synctest.Test(t, func(t *testing.T) {
		if err := c.Delete(ctx, nc); err != nil {
			t.Fatal(err)
		}
		// loop() is what controller-runtime does for one key: reconcile, wait RequeueAfter, repeat; stop when settled.
		loop := func(f func() (reconcile.Result, error)) {
			for i := 0; i < 5000; i++ {
				res, err := f()
				if err != nil {
					t.Fatal(err)
				}
				r.reconciles++
				if res.Requeue { //nolint
					time.Sleep(100 * time.Millisecond)
					continue
				}
				if res.RequeueAfter == 0 {
					return
				}
				time.Sleep(res.RequeueAfter)
			}
		}
		lifecycleOnce := func() (reconcile.Result, error) {
			cur := &v1.NodeClaim{}
			if err := c.Get(ctx, client.ObjectKeyFromObject(nc), cur); err != nil {
				return reconcile.Result{}, client.IgnoreNotFound(err)
			}
			return life.Reconcile(ctx, cur)
		}
		loop(lifecycleOnce) // registered: deletes the Node and waits. Unregistered: polls itself.
		if registered {
			loop(func() (reconcile.Result, error) {
				cur := &corev1.Node{}
				if err := c.Get(ctx, client.ObjectKeyFromObject(node), cur); err != nil {
					return reconcile.Result{}, client.IgnoreNotFound(err)
				}
				// kubelet stops reporting ~50 s after shutdown (node-monitor-grace-period)
				if notReadyAfterTerminate && !cp.started.IsZero() && time.Since(cp.started) > 50*time.Second {
					cur.Status.Conditions[0].Status = corev1.ConditionUnknown
					if err := c.Status().Update(ctx, cur); err != nil {
						return reconcile.Result{}, err
					}
				}
				return term.Reconcile(ctx, cur)
			})
			loop(lifecycleOnce) // the Node watch event re-triggers the NodeClaim lifecycle controller
		}
		if err := c.Get(ctx, client.ObjectKeyFromObject(nc), &v1.NodeClaim{}); !apierrors.IsNotFound(err) {
			t.Fatalf("nodeclaim still exists: %v", err)
		}
		r.del, r.get, r.nfDel = cp.del, cp.get, cp.nfDel
		r.lag = time.Since(cp.started) - T
	})
	return r
}

func TestCallCounts(t *testing.T) {
	fmt.Printf("%-13s %-10s %8s %7s %13s %6s %12s\n", "path", "T", "Delete", "Get", "Delete(404)", "recon", "removal lag")
	for _, s := range []struct {
		n             string
		reg, notReady bool
	}{{"registered", true, false}, {"reg+NotReady", true, true}, {"unregistered", false, false}} {
		for _, T := range []time.Duration{2, 32, 62, 122, 302, 602} {
			r := run(t, T*time.Second, s.reg, s.notReady)
			fmt.Printf("%-13s %-10s %8d %7d %13d %6d %12s\n", s.n, T*time.Second, r.del, r.get, r.nfDel, r.reconciles, r.lag)
		}
	}
}
