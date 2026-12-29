"""Standalone worker-setup controls for ray_run.py 16 --probe. No Ray edits."""

import copy
import sys
from collections import Counter
from pathlib import Path

import pytest


def offline(event, args):
    if event in {
        "socket.connect", "socket.sendto", "socket.getaddrinfo",
        "socket.gethostbyname", "os.system", "subprocess.Popen",
    }:
        raise RuntimeError(f"Offline replay rejected {event}")


if __name__ == "__main__":
    sys.addaudithook(offline)


@pytest.mark.parametrize("shape", ["min", "head", "workers"])
@pytest.mark.parametrize("response", ["default", "empty-json"])
def test_worker_setup(shape, response):
    """Recreate the three Min* worker configurations and drain both updaters."""
    from ray.autoscaler.tags import (
        NODE_KIND_HEAD, NODE_KIND_WORKER, STATUS_UP_TO_DATE, STATUS_UPDATE_FAILED,
        TAG_RAY_NODE_KIND, TAG_RAY_NODE_STATUS, TAG_RAY_USER_NODE_TYPE,
    )
    from ray.tests import test_resource_demand_scheduler as suite

    fixture = suite.AutoscalingTest()
    fixture.setUp()
    try:
        config = copy.deepcopy(suite.MULTI_WORKER_CLUSTER)
        types = config["available_node_types"]
        if shape == "min":
            types["m4.large"]["min_workers"] = 2
        elif shape == "head":
            types["empty_node"].update(min_workers=2, max_workers=2)
        else:
            config.update(max_workers=50, idle_timeout_minutes=1)
            types["m4.large"]["min_workers"] = 1
            types["p2.8xlarge"]["min_workers"] = 1
        provider = fixture.provider = suite.MockProvider()
        runner = suite.MockProcessRunner()
        if response == "empty-json":
            runner.respond_to_call("json .Config.Env", ["[]", "[]"])

        def add(kind, node_type, count):
            tags = {
                TAG_RAY_NODE_KIND: kind,
                TAG_RAY_NODE_STATUS: STATUS_UP_TO_DATE,
                TAG_RAY_USER_NODE_TYPE: node_type,
            }
            provider.create_node({}, tags, count)

        add(NODE_KIND_HEAD, "empty_node", 1)
        lm = suite.LoadMetrics()
        autoscaler = suite.MockAutoscaler(
            fixture.write_config(config), lm, suite.MockGcsClient(),
            max_failures=0, process_runner=runner, update_interval_s=0,
        )
        autoscaler.update()
        fixture.waitForNodes(3)
        if shape == "workers":
            add(NODE_KIND_WORKER, "p2.8xlarge", 2)
            add(NODE_KIND_WORKER, "m4.16xlarge", 2)
            for ip in provider.non_terminated_node_ips({}):
                lm.ray_nodes_last_used_time_by_ip[ip] = -60
            suite.fill_in_node_ids(provider, lm)
        autoscaler.update()
        fixture.waitForNodes(3)
        updaters = autoscaler.updaters
        assert len(updaters) == 2
        for updater in updaters.values():
            updater.join(timeout=30)
            assert not updater.is_alive()
        calls = runner.command_history()
        assert sum("json .Config.Env" in cmd for cmd in calls) == 2
        assert not runner.call_response
        expected = STATUS_UP_TO_DATE if response == "empty-json" else STATUS_UPDATE_FAILED
        assert [provider.node_tags(n)[TAG_RAY_NODE_STATUS] for n in updaters] == [
            expected, expected
        ]
        assert sum("start_ray_worker" in cmd for cmd in calls) == (
            2 if response == "empty-json" else 0
        )
    finally:
        fixture.tearDown()


class Observe:
    def __init__(self):
        self.threads = Counter()
        self.other = Counter()

    def pytest_warning_recorded(self, warning_message, when, nodeid):
        warning = warning_message
        if warning.category is pytest.PytestUnhandledThreadExceptionWarning:
            message = str(warning.message)
            assert "json.loads(image_env)" in message
            assert "JSONDecodeError: Expecting value: line 1 column 1 (char 0)" in message
            self.threads[nodeid.rsplit("[", 1)[-1].rstrip("]")] += 1
        else:
            self.other[(warning.category.__name__, Path(warning.filename).name,
                        warning.lineno)] += 1


if __name__ == "__main__":
    observer = Observe()
    code = pytest.main(
        ["-q", "--noconftest", "-p", "no:cacheprovider", "--rootdir",
         str(Path(__file__).parent), __file__],
        plugins=[observer],
    )
    print("Worker JSON warnings", sorted(observer.threads.items()))
    print("Other warnings", sorted(observer.other.items()))
    if code:
        raise SystemExit(code)
    assert observer.threads == Counter(
        {"default-min": 2, "default-head": 2, "default-workers": 2}
    )
