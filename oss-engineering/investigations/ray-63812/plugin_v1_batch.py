"""pytest plugin: run the v1 tests with prototype_v1.fast installed."""
import prototype_v1
prototype_v1.r.get_nodes_for = prototype_v1.fast
