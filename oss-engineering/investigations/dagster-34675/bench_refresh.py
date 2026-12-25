"""End to end: same call the daemon controller makes every 60 s (WorkspaceProcessContext.refresh_workspace)
against a real gRPC code server subprocess. Usage: N=1000 KIND=cron CRON='0 6 * * *' python bench_refresh.py"""
import os, pathlib, statistics, time, warnings
warnings.filterwarnings("ignore")
import dagster as dg
from dagster._core.definitions import freshness
from dagster._core.workspace.context import WorkspaceProcessContext
from dagster._core.workspace.load_target import PythonFileTarget
from dagster._core.test_utils import instance_for_test

here = pathlib.Path(__file__).parent
calls = [0]
orig = freshness.get_smallest_cron_interval
def counted(*a, **k):
    calls[0] += 1
    return orig(*a, **k)
if __name__ == "__main__":
    with instance_for_test() as inst:
        t = PythonFileTarget(python_file=str(here / "repo_defs.py"), attribute=None, working_directory=str(here), location_name="loc")
        with WorkspaceProcessContext(inst, t) as ctx:
            entry = ctx.get_current_workspace().code_location_entries["loc"]
            assert entry.load_error is None, entry.load_error
            ctx.refresh_workspace()
            cpu = []
            for _ in range(3):
                c = time.process_time(); ctx.refresh_workspace(); cpu.append(time.process_time() - c)
            freshness.get_smallest_cron_interval = counted
            ctx.refresh_workspace()
            freshness.get_smallest_cron_interval = orig
            print(f"{os.environ.get('KIND')},{os.environ.get('CRON','')},N={os.environ.get('N')},refresh_cpu_s={[round(x,3) for x in cpu]},median={statistics.median(cpu):.3f},interval_calls_per_refresh={calls[0]}", flush=True)
