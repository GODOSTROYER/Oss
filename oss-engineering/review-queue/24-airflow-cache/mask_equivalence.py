"""Check two trusted trees. Put the patched shared/secrets_masker/src first on PYTHONPATH."""

from __future__ import annotations

import importlib.util
import sys
import random
from pathlib import Path

from airflow_shared.secrets_masker import secrets_masker as after

base, candidate = map(Path, sys.argv[1:])
rel = Path("shared/secrets_masker/src/airflow_shared/secrets_masker/secrets_masker.py")
spec = importlib.util.spec_from_file_location("mask_before", base / rel)
before = importlib.util.module_from_spec(spec)
spec.loader.exec_module(before)
assert Path(after.__file__).samefile(candidate / rel)
print("before", before.__file__, "\nafter", after.__file__)


class Unhashable(str):
    """Keep string semantics but make a hash lookup invalid."""

    __hash__ = None


r = random.Random(532185)
fields = sorted(before.DEFAULT_SENSITIVE_FIELDS)
names = ["event", "filename", "level", "lineno", "logger", "timestamp"]
pool = names + ["log", "ent", "file", "name", "ev", "timestamp", "time", "stamp", "level", "𝑧"]
mixed = [
    "  apiKey",
    "OAuth",
    "kube_config_path",
    "extra__x__kubeConfig",
    "extra__x__kubeConfigPath",
    "credential",
    "certificate_data",
    "serviceAccount",
    "primaryKey",
    "FoO𝑧",
    "privateKey",
    "LEVEL",
    "LOGGER",
    "logger ",
    "eve-nt",
    "oauth2Token",
    "private KEY",
    "password",
    "PrivateKEY",
    "key",
    "auth.header",
    "Secret",
    "appKey",
    "prefix__kubeConfig",
    "proxy-password",
    "other",
    "event_id",
    "routingKey",
    "keytab",
    "evt",
    "key_file",
    "secretish",
    "🔥",
    "x" * 512 + "aPiKey",
    " ",
]
others = [1, (), {}, None, ["event"], b"logger", Unhashable("logger"), Unhashable("privateKey"), ""]
pairs = [(before.SecretsMasker(), after.SecretsMasker()) for _ in range(3)]
checks = 0
rounds = 2000
for i in range(rounds):
    old, new = r.choice(pairs)
    conf = [""] if i % 37 == 0 else r.sample(pool, r.randrange(6)) + (fields if i % 2 else [])
    enabled = i % 7 != 0
    for m in old, new:
        m.hide_sensitive_var_conn_fields = enabled
        if i % 3:
            m.sensitive_variables_fields[:] = conf
        else:
            m.sensitive_variables_fields = conf[:]
        if i % 5 == 0:
            m.reset_masker()
            m.add_mask("registered-value")
    for key in names * 2 + mixed + others + [f"private-name-{i}"]:
        assert old.should_hide_value_for_key(key) == new.should_hide_value_for_key(key), (i, key)
        checks += 1
    record = {
        key: r.choice(["test", "registered-value", 123, {"credential": "sensitive", "owner": "foo"}])
        for key in names + r.sample(mixed, 4) + [f"private-name-{i}"]
    }
    red = old.redact(record)
    assert new.redact(record) == red, (i, "redaction")
    assert new.merge(red, record) == old.merge(red, record), (i, "merge")
    assert set(new._log_field_cache[1]).issubset(names)
    checks += 2
print("Equivalent decisions, redactions, merges", checks, "across", rounds, "config changes, seed 532185")
