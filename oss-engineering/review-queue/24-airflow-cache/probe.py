"""Exercise the supervisor's JSON log processor and Airflow's two public task readers.

Run with the Airflow dependencies and one trusted checkout. The script builds a
fresh source overlay, uses a private SQLite database and emits paired.py samples.
CPU times exclude fixture generation, instrumentation and correctness checks.
"""

from __future__ import annotations

import argparse
import inspect
import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import process_time_ns
from unittest.mock import patch

SETUP = (
    Path(__file__).resolve().parents[2]
    / "investigations/airflow-66158/setup_overlay.sh"
)
MARKER = "synthetic-probe-marker"


def log_lines(count, nested=False):
    lines, expected = [], []
    for i in range(count):
        row = {
            "timestamp": "2026-12-24T00:00:00Z",
            "level": "info",
            "event": f"processed record {i} of {count} in batch",
            "logger": "airflow.task.operators.my_dag.MyOperator",
            "filename": "my_dag.py",
            "lineno": 42,
        }
        if nested:
            row["context"] = {
                "accessToken": i,
                "extra__svc__appKey": 7,
                f"partition_{i}": MARKER,
            }
        lines.append(json.dumps(row).encode() + b"\n")
        if nested:
            row["context"] = dict.fromkeys(row["context"], "***")
        expected.append(row)
    return lines, expected


def mask_probe(overlay):
    import structlog
    from airflow.sdk._shared.secrets_masker import secrets_masker as sm
    from airflow.sdk.execution_time import supervisor
    from airflow.sdk.log import configure_logging, logging_processors

    for module in (sm, supervisor):
        assert Path(module.__file__).is_relative_to(overlay)
    configure_logging(json_output=True, output=io.BytesIO())
    masker = sm._secrets_masker()
    assert set(masker.sensitive_variables_fields) == sm.DEFAULT_SENSITIVE_FIELDS
    masker.enable_log_masking()
    masker.reset_masker()
    sm.mask_secret(MARKER, "password")

    def run(lines, expected):
        out = io.BytesIO()
        logger = structlog.wrap_logger(
            structlog.BytesLogger(out), processors=logging_processors(json_output=True)
        ).bind()
        consumer = supervisor.process_log_messages_from_subprocess((logger,))
        next(consumer)
        start = process_time_ns()
        for line in lines:
            consumer.send(line)
        elapsed = process_time_ns() - start
        consumer.close()
        assert [json.loads(line) for line in out.getvalue().splitlines()] == expected
        return elapsed / (1000 * len(lines))

    # Count the two non-word substitutions per classification separately, starting cold.
    with patch.object(sm, "_NON_WORD_RE", wraps=sm._NON_WORD_RE) as pattern:
        run(*log_lines(32))
    measurements = {"mask-32-lines-nonword-subs": pattern.sub.call_count}
    for label, nested in (("short", False), ("nested", True)):
        lines, expected = log_lines(4096, nested)
        measurements[f"mask-{label}-cpu-us"] = median(
            run(lines, expected) for _ in range(3)
        )

    # Negative control for the uncached path, one distinct field name per lookup.
    keys = [f"partition_{i}" for i in range(8192)]
    samples = []
    for _ in range(3):
        start = process_time_ns()
        results = [masker.should_hide_value_for_key(k) for k in keys]
        samples.append((process_time_ns() - start) / (1000 * len(keys)))
        assert not any(results)
    measurements["mask-distinct-key-cpu-us"] = median(samples)

    # Recheck the same hot key after in-place edits, replacement and toggling.
    other = sm.SecretsMasker()
    fields = masker.sensitive_variables_fields
    fields.append("eve")
    assert masker.redact({"event": [1, 2]}) == {"event": ["***", "***"]}
    assert not other.should_hide_value_for_key("event")
    masker.hide_sensitive_var_conn_fields = False
    assert not masker.should_hide_value_for_key("event")
    masker.hide_sensitive_var_conn_fields = True
    assert masker.should_hide_value_for_key("event")
    fields.pop()
    assert not masker.should_hide_value_for_key("event")
    masker.sensitive_variables_fields = ["event"]
    assert masker.should_hide_value_for_key("event")
    masker.sensitive_variables_fields = fields
    assert not masker.should_hide_value_for_key("event")
    return measurements


def dag_probe(overlay, database):
    from airflow import models, settings
    from airflow.api_fastapi.core_api.datamodels.tasks import TaskResponse
    from airflow.api_fastapi.core_api.routes.public import tasks
    from airflow.models import dagbag
    from airflow.models.base import Base
    from airflow.models.dag import DagModel
    from airflow.models.dagbundle import DagBundleModel
    from airflow.models.serialized_dag import SerializedDagModel
    from airflow.providers.standard.operators.empty import EmptyOperator
    from airflow.sdk import DAG
    from airflow.sdk.importers import DagSourceCode
    from airflow.serialization.serialized_objects import (
        DagSerialization,
        LazyDeserializedDAG,
    )
    from airflow.utils.session import create_session
    from sqlalchemy import event, func, select

    for module in (dagbag, tasks, settings):
        assert Path(module.__file__).is_relative_to(overlay)
    assert settings.engine.url.database == str(database)
    models.import_all_models()
    Base.metadata.create_all(settings.engine)
    dag_id = "review"
    with create_session(scoped=False) as session:
        session.add_all(DagBundleModel(name=b) for b in ("source", "other"))
        session.flush()
        session.add(DagModel(dag_id=dag_id, bundle_name="source"))

    def write(count, bundle="source"):
        with DAG(dag_id, schedule=None, params={"status": ["ready"]}) as dag:
            dag.fileloc = f"/tmp/{bundle}.py"
            previous = None
            for i in range(count):
                task = EmptyOperator(task_id=f"partition_{i:04}")
                if previous is not None:
                    previous >> task
                previous = task
        with create_session(scoped=False) as session:
            wrote = SerializedDagModel.write_dag(
                LazyDeserializedDAG.from_dag(dag),
                bundle_name=bundle,
                session=session,
                dag_source_code=DagSourceCode("pass", "python"),
            )
            assert wrote
            session.flush()
            row = SerializedDagModel.get(dag_id, session=session)
            size = session.scalar(select(func.length(SerializedDagModel._data)))
            return row.dag_version_id, row.dag_hash, size

    bag = dagbag.CachedDBDagBag(
        cache_size=64, cache_ttl=3600, stats_prefix="api_server.dag_bag"
    )

    def task_response(session):
        task = tasks.get_task(dag_id, "partition_0000", session, bag)
        return TaskResponse.model_validate(task)

    def request(all_tasks=False):
        with create_session(scoped=False) as session:
            if all_tasks:
                response = tasks.get_tasks(dag_id, bag, session, order_by="-task_id")
            else:
                response = task_response(session)
            return response.model_dump_json()

    def measure(n, *, all_tasks=False, cold=False):
        expected = request(all_tasks)
        samples = []
        for _ in range(n):
            if cold:
                bag.clear_cache()
            start = process_time_ns()
            actual = request(all_tasks)
            samples.append(process_time_ns() - start)
            assert actual == expected
        return median(samples) / 1_000_000

    # Use the same read-only mode as the routes if this checkout supports it.
    latest = bag.get_latest_version_of_dag
    options = (
        {"read_only": True}
        if "read_only" in inspect.signature(latest).parameters
        else {}
    )

    def read(**kwargs):
        with create_session(scoped=False) as session:
            return latest(dag_id, session=session, **kwargs)

    version, old_hash, _ = write(3)
    measurements = {"dag-task-3-cpu-ms": measure(31)}

    def read_version():
        with create_session(scoped=False) as session:
            return bag.get_dag(version, session=session)

    # Mutations in one response or writable Dag must not affect another request.
    expected = request()
    with create_session(scoped=False) as session:
        response = task_response(session)
    response.params["status"]["value"].append("changed")
    response.params["status"]["schema"]["title"] = "changed"
    response.downstream_task_ids.clear()
    assert request() == expected
    writable = read()
    writable.params["status"].append("changed")
    writable.get_task("partition_0000").downstream_task_ids.clear()
    current = read(**options)
    assert current.params["status"] == ["ready"]
    assert current.get_task("partition_0000").downstream_task_ids == {"partition_0001"}
    assert request() == expected

    # Once latest sees a change, the version-specific cache must agree, even
    # inside the normal revalidation window and even on a same-hash move.
    assert len(read_version().tasks) == 3
    same, changed_hash, _ = write(4)
    assert same == version and changed_hash != old_hash
    assert len(read(**options).tasks) == 4
    assert len(read_version().tasks) == 4
    # A move across bundles can change fileloc with the same version ID and hash.
    same, same_hash, _ = write(4, "other")
    assert same == version and same_hash == changed_hash
    assert read(**options).fileloc == "/tmp/other.py"
    assert read_version().fileloc == "/tmp/other.py"

    # A retained ORM row can have old decoded data after its columns refresh.
    # It must not populate the shared cache with old tasks under the new hash.
    with create_session(scoped=False) as retained:
        row = SerializedDagModel.get(dag_id, session=retained)
        assert len(row.dag.tasks) == 4
        retained.commit()
        same, _, _ = write(5, "other")
        assert same == version
        retained.expire(row)
        visible = latest(dag_id, session=retained, **options)
        if options:
            assert len(visible.tasks) == 5
    assert len(read(**options).tasks) == 5

    same, _, size = write(535)
    assert same == version
    assert len(read(**options).tasks) == 535
    collection = json.loads(request(all_tasks=True))
    assert collection["total_entries"] == 535
    assert [task["task_id"] for task in collection["tasks"]] == [
        f"partition_{i:04}" for i in reversed(range(535))
    ]
    assert collection["tasks"][-1] == json.loads(expected)
    measurements["dag-535-stored-length"] = size
    measurements["dag-task-535-cpu-ms"] = measure(11)
    measurements["dag-list-535-cpu-ms"] = measure(7, all_tasks=True)
    measurements["dag-cold-535-cpu-ms"] = measure(7, cold=True)

    # A cold read plus four repeats gives positive counts on both checkouts.
    bag.clear_cache()
    selects = []

    def count_selects(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            selects.append(statement)

    event.listen(settings.engine, "before_cursor_execute", count_selects)
    try:
        with patch.object(
            DagSerialization, "from_dict", wraps=DagSerialization.from_dict
        ) as decode:
            responses = [request() for _ in range(5)]
            assert len(set(responses)) == 1
            measurements["dag-5-reads-decodes"] = decode.call_count
            measurements["dag-5-reads-selects"] = len(selects)
    finally:
        event.remove(settings.engine, "before_cursor_execute", count_selects)
    with create_session(scoped=False) as session:
        session.delete(SerializedDagModel.get(dag_id, session=session))
    assert read(**options) is None
    settings.engine.dispose()
    return measurements


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--only", choices=("mask", "dag"))
    args = parser.parse_args()
    results = {}
    with TemporaryDirectory() as tmp, redirect_stdout(sys.stderr):
        overlay = Path(tmp) / "overlay"
        database = Path(tmp) / "probe.db"
        subprocess.run(["bash", SETUP, args.checkout.resolve(), overlay], check=True)
        sys.path.insert(0, str(overlay))
        # Never load deployment configuration or credentials into this process.
        for key in list(os.environ):
            if key.startswith(("AIRFLOW_", "_AIRFLOW_")):
                del os.environ[key]
        os.environ.update(
            AIRFLOW_HOME=tmp,
            AIRFLOW__CORE__LOAD_EXAMPLES="False",
            AIRFLOW__DATABASE__SQL_ALCHEMY_CONN=f"sqlite:///{database}",
        )
        if args.only != "mask":
            results.update(dag_probe(overlay, database))
        if args.only != "dag":
            results.update(mask_probe(overlay))
    for name, value in results.items():
        assert value > 0
        print(name, value)


if __name__ == "__main__":
    main()
