"""pytest/bench plugin, exploratory only: _try_schedule takes a shallow node list and
copies only IPPR nodes (the only ones it mutates in place) instead of deep-copying all."""
import copy, sys
from ray.autoscaler.v2 import scheduler as s
C = s.ResourceDemandScheduler.ScheduleContext
_full = C.get_nodes
def get_nodes(self):
    if sys._getframe(1).f_code.co_name == "_try_schedule":
        return [copy.deepcopy(n) if n.ippr_status is not None else n for n in self._nodes]
    return _full(self)
C.get_nodes = get_nodes
