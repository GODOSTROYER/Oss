"""Growth of croniter's TIMESTAMP_TO_DT_CACHE per deserialization (the symptom reported in #34675)."""
import importlib
from datetime import timedelta
from dagster import FreshnessPolicy
from dagster._serdes import deserialize_value, serialize_value
m = importlib.import_module("dagster._vendored.croniter.croniter")
for c in ["0 6 * * *", "0 6,12 * * *"]:
    s = serialize_value(FreshnessPolicy.cron(deadline_cron=c, lower_bound_delta=timedelta(minutes=5)))
    deserialize_value(s); a = len(m.TIMESTAMP_TO_DT_CACHE)
    for _ in range(50): deserialize_value(s)
    print(c, "entries added by 50 deserializations:", len(m.TIMESTAMP_TO_DT_CACHE) - a)
