"""device= must keep working (cf. #7961: a torch formatter optimisation was reverted for dropping device).
usage: XLA_FLAGS=--xla_force_host_platform_device_count=2 PYTHONPATH=<tree>/src python jax_device.py"""
import jax
from datasets import IterableDataset
dev = str(jax.devices()[1])
ds = IterableDataset.from_generator(lambda: iter([{"x": [1, 2]}])).with_format("jax")
from datasets.formatting.jax_formatter import JaxFormatter
x = JaxFormatter(device=dev).recursive_tensorize({"x": [[1, 2], [3, 4]]})["x"]
print("requested", dev, "got", x.devices())
from datasets import Dataset
for name, col in {"flat list": [[1, 2]], "nested list": [[[1, 2], [3, 4]]], "scalar": [1]}.items():
    d = Dataset.from_dict({"x": col}).with_format("jax", device=dev)
    print("map-style", name, "row:", d[0]["x"].devices(), "batch:", d[:1]["x"].devices() if hasattr(d[:1]["x"], "devices") else type(d[:1]["x"]))
