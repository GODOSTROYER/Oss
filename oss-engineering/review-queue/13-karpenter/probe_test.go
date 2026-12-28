// Additional checks for the investigation's core-callcount test harness.
// replay.py inserts one observer call into a temporary copy of that file.
package corecallcount

import (
	"context"
	"fmt"
	"os"
	"slices"
	"strconv"
	"strings"
	"testing"
	"time"

	corev1 "k8s.io/api/core/v1"
	apierrors "k8s.io/apimachinery/pkg/api/errors"
	"sigs.k8s.io/controller-runtime/pkg/client"
	"sigs.k8s.io/controller-runtime/pkg/reconcile"

	v1 "sigs.k8s.io/karpenter/pkg/apis/v1"
)

// Fake-client reads here do not go through the cloud provider. They check both
// finalizers after each reconcile, before virtual time advances to another poll.
func checkReconcile(t *testing.T, ctx context.Context, c client.Client, cp *asyncProvider,
	nc *v1.NodeClaim, node *corev1.Node, registered bool, result reconcile.Result,
) {
	t.Helper()
	if cp.gone() {
		if !result.IsZero() {
			t.Fatalf("requeued after provider reported NotFound: %+v", result)
		}
		if registered {
			if err := c.Get(ctx, client.ObjectKeyFromObject(node), &corev1.Node{}); !apierrors.IsNotFound(err) {
				t.Fatalf("expected Node removal on completion, got %v", err)
			}
		}
		return
	}
	pending := func(original, current client.Object) {
		t.Helper()
		if err := c.Get(ctx, client.ObjectKeyFromObject(original), current); err != nil {
			t.Fatalf("reading pending %T: %v", original, err)
		}
		if !slices.Contains(current.GetFinalizers(), v1.TerminationFinalizer) {
			t.Fatalf("%T lost its finalizer before provider completion", current)
		}
	}
	pending(nc, &v1.NodeClaim{})
	if registered {
		pending(node, &corev1.Node{})
	}
	if cp.started.IsZero() {
		return // initial Node deletion or drain
	}
	d := result.RequeueAfter
	if result.Requeue || d < 5*time.Second || d > 30*time.Second || (cp.del == 1 && d != 5*time.Second) {
		t.Fatalf("unexpected pending poll at %v: %+v", time.Since(cp.started), result)
	}
}

func TestPollingReplay(t *testing.T) {
	for _, path := range []string{"registered", "unknown-after-50s", "unregistered"} {
		for _, duration := range strings.Split(os.Getenv("POLL_DURATIONS_MS"), ",") {
			ms, err := strconv.ParseInt(duration, 10, 64)
			if err != nil {
				t.Fatal(err)
			}
			t.Run(path+"/"+duration, func(t *testing.T) {
				r := run(t, time.Duration(ms)*time.Millisecond, path != "unregistered", path == "unknown-after-50s")
				fmt.Printf("POLL %s %d %d %d %d %d %d\n", path, ms, r.del, r.get, r.nfDel, r.reconciles, r.lag.Nanoseconds())
			})
		}
	}
}
