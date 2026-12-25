"""Expose the read-only clone's test packages to the installed wheel (compiled parts come from the wheel)."""
import ray, ray.autoscaler.v2 as v2
C = "/home/user/ray-project/ray/python/ray"
ray.__path__.append(C)            # ray.tests
v2.__path__.append(C + "/autoscaler/v2")   # ray.autoscaler.v2.tests
