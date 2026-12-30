"""Drive actual SQLite row replacements through the SDK log reader and masking processor."""

from __future__ import annotations

import argparse
import csv
import itertools
import os
import socket
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import msgspec
import structlog


def run(files, modules, path, label):
    from airflow import models, settings
    from airflow._shared.secrets_masker import secrets_masker as core
    from airflow.models import serialized_dag
    from airflow.models.base import Base
    from airflow.models.dag import DagModel
    from airflow.models.dagbundle import DagBundleModel
    from airflow.providers.standard.operators.empty import EmptyOperator
    from airflow.sdk import DAG, log
    from airflow.sdk._shared.secrets_masker import secrets_masker as sdk
    from airflow.sdk.execution_time import supervisor
    from airflow.sdk.importers import DagSourceCode
    from airflow.serialization.serialized_objects import LazyDeserializedDAG
    from airflow.utils.session import create_session
    from airflow_shared.secrets_masker import secrets_masker as shared

    for module in (settings, serialized_dag, core, log, supervisor, sdk):
        if not Path(module.__file__).resolve().is_relative_to(modules):
            raise RuntimeError(f"Unexpected module location for {module.__name__}")
    source = Path("shared/secrets_masker/src/airflow_shared/secrets_masker/secrets_masker.py")
    if not Path(shared.__file__).samefile(source):
        raise RuntimeError("Expected the canonical masker module")
    if any(Path(module.__file__).read_bytes() != source.read_bytes() for module in (core, sdk)):
        raise RuntimeError("Mismatched core or SDK vendored masker")
    engine = settings.engine
    if engine.dialect.name != "sqlite" or engine.url.database != str(path):
        raise RuntimeError("Expected a private SQLite database")
    model = serialized_dag.SerializedDagModel
    patched = label == "after"

    def write(name, compressed, change=None):
        with DAG(name, schedule=None) as draft:
            EmptyOperator(task_id="task", owner="after" if change == "owner" else "before")
        moved = change == "move"
        draft.fileloc = "moved.py" if moved else "first.py"
        with (
            patch.object(serialized_dag, "_COMPRESS_SERIALIZED_DAGS", compressed),
            create_session(scoped=False) as writer,
        ):
            wrote = model.write_dag(
                LazyDeserializedDAG.from_dag(draft),
                bundle_name="second" if moved else "first",
                session=writer,
                dag_source_code=DagSourceCode("pass", "python"),
            )
            if not wrote:
                raise AssertionError("Serialized Dag write was skipped")
            writer.flush()
            row = model.get(name, session=writer)
            if bool(row._data_compressed) != compressed:
                raise AssertionError("Wrong storage mode after writing")
            return row.dag_version_id, row.dag_hash

    def wire(dag):
        return msgspec.json.encode(
            {
                "level": "info",
                "event": f"{dag.get_task('task').owner} café demo-literal",
                "filename": dag.fileloc,
                "logger": "airflow.task",
                "extra_credential": "demo-field",
            }
        )

    def check(name, change, initial, final):
        version, old_hash = write(name, initial)
        capture = structlog.testing.LogCapture()
        logger = structlog.wrap_logger(None, processors=[log.mask_logs, capture]).bind()
        masker = sdk._secrets_masker()
        masker.reset_masker()
        masker.sensitive_variables_fields = sorted(sdk.DEFAULT_SENSITIVE_FIELDS)
        masker.hide_sensitive_var_conn_fields = True
        masker.add_mask("demo-literal")

        def drain(chunk):
            writer.sendall(chunk)
            while True:
                try:
                    active = callback(reader)
                except BlockingIOError:
                    return
                if active is not True:
                    raise AssertionError("Premature EOF")

        reader, writer = socket.socketpair()
        with reader, writer, create_session(scoped=False) as session:
            row = model.get(name, session=session)
            first = wire(row.dag) + b"\n"
            session.commit()
            split = first.index("é".encode()) + 1
            callback, _ = supervisor.make_buffered_socket_reader(
                supervisor.process_log_messages_from_subprocess((logger,)),
                data=first[:split],
                on_close=lambda sock: sock.close(),
                buffer_size=17,
            )
            reader.setblocking(False)
            writer.settimeout(2)
            drain(first[split:])
            if len(capture.entries) != 1:
                raise AssertionError("Expected one complete record")
            if patched and masker._log_field_cache[1]["logger"] is not False:
                raise AssertionError("Logger should be public at first")
            masker.sensitive_variables_fields.append("logger")
            new_version, new_hash = write(name, final, change)
            if new_version != version or (new_hash == old_hash) != (change == "move"):
                raise AssertionError("Expected an in-place rewrite with a new hash only for owner changes")
            session.refresh(row)
            if row.dag_hash != new_hash or bool(row._data_compressed) != final:
                raise AssertionError("Session did not refresh the retained row")
            drain(wire(row.dag))
            if len(capture.entries) != 1:
                raise AssertionError("Partial line delivered too early")
            writer.shutdown(socket.SHUT_WR)
            if callback(reader) is not False or callback(reader) is not False:
                raise AssertionError("Expected repeated EOF to stop the reader")

        if len(capture.entries) != 2:
            raise AssertionError("Expected exactly two records")
        for index, event in enumerate(capture.entries):
            if event["extra_credential"] != "***" or "demo-" in repr(event):
                raise AssertionError("An unmasked test value reached capture")
            if event["logger"] != ("***" if index else "airflow.task"):
                raise AssertionError("Logger rule changed in place")
            owner = "after" if index and patched and change == "owner" else "before"
            path = "moved.py" if index and patched and change == "move" else "first.py"
            if event["event"] != f"{owner} café ***" or event["filename"] != path:
                raise AssertionError("Wrong owner, path or UTF-8 message")
        if patched:
            decisions = masker._log_field_cache[1]
            if decisions["logger"] is not True or not set(decisions) <= sdk._DEFAULT_LOG_FIELDS:
                raise AssertionError("Field decisions were stale or included arbitrary keys")
        last = capture.entries[-1]
        return (
            change,
            int(initial),
            int(final),
            last["event"].split()[0],
            last["filename"],
            len(capture.entries),
        )

    cases = list(itertools.product(("owner", "move"), (False, True), (False, True)))
    try:
        models.import_all_models()
        Base.metadata.create_all(engine)
        with create_session(scoped=False) as session:
            session.add_all([DagBundleModel(name="first"), DagBundleModel(name="second")])
            session.flush()
            for i in range(len(cases)):
                session.add(DagModel(dag_id=f"flow_{i}", bundle_name="first"))
        with (files / f"flow-{label}.csv").open("x", newline="") as stream:
            report = csv.writer(stream, lineterminator="\n")
            report.writerow(["change", "initial_zlib", "final_zlib", "last_owner", "last_path", "records"])
            for i, case in enumerate(cases):
                report.writerow(check(f"flow_{i}", *case))
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path)
    parser.add_argument("label", choices=["before", "after"])
    args = parser.parse_args()
    modules = (args.files / f"modules-{args.label}").resolve(strict=True)
    for name in list(os.environ):
        if name.startswith(("AIRFLOW_", "_AIRFLOW_")):
            del os.environ[name]
    with TemporaryDirectory() as home:
        path = Path(home).resolve() / "flow.db"
        os.environ.update(
            AIRFLOW_HOME=home,
            AIRFLOW__CORE__LOAD_EXAMPLES="False",
            AIRFLOW__DATABASE__SQL_ALCHEMY_CONN=f"sqlite:///{path}",
        )
        run(args.files, modules, path, args.label)


if __name__ == "__main__":
    main()
