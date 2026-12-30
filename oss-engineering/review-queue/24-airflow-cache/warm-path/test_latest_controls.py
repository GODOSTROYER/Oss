"""Bound the latest-row check with fixed write times and real SQLite sessions."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path
from unittest.mock import PropertyMock, patch

import pytest
import time_machine
from sqlalchemy import event

from airflow.models import dagbag, serialized_dag
from airflow.models.dagbag import CachedDBDagBag
from airflow.models.serialized_dag import SerializedDagModel
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.serialization.serialized_objects import LazyDeserializedDAG
from airflow.utils.session import create_session


@pytest.mark.parametrize(
    ("initial_storage", "final_storage"),
    [(False, False), (False, True), (True, False), (True, True)],
    ids=["raw-raw", "raw-compressed", "compressed-raw", "compressed-compressed"],
)
@pytest.mark.parametrize("hours", [-1, 1, 0], ids=["earlier", "later", "identical"])
def test_latest_after_move_at_fixed_time(
    dag_maker, testing_dag_bundle, monkeypatch, initial_storage, final_storage, hours
):
    for module in (dagbag, serialized_dag):
        assert Path(module.__file__).resolve().is_relative_to(Path(os.environ["CONTROL_MODULES"]))
    monkeypatch.setattr(serialized_dag, "_COMPRESS_SERIALIZED_DAGS", initial_storage)
    dag_id = f"move_{int(initial_storage)}_{int(final_storage)}_{hours}"
    with dag_maker(dag_id, fileloc="first.py") as dag:
        EmptyOperator(task_id="task")
    bag = CachedDBDagBag(cache_size=2, cache_ttl=0, stats_prefix="test.dag_bag")

    def lookup():
        with create_session(scoped=False) as session:
            return bag.get_latest_version_of_dag(dag_id, session=session)

    def check_hit(expected):
        statements = []

        def record(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement)

        with (
            create_session(scoped=False) as session,
            patch.object(SerializedDagModel, "data", new_callable=PropertyMock) as payload,
            patch.object(SerializedDagModel, "dag", new_callable=PropertyMock) as deserialize,
            patch("zlib.decompress", side_effect=AssertionError("warm hit inflated compressed bytes")),
        ):
            conn = session.connection()
            event.listen(conn, "before_cursor_execute", record)
            try:
                assert bag.get_latest_version_of_dag(dag_id, session=session) is expected
            finally:
                event.remove(conn, "before_cursor_execute", record)
            payload.assert_not_called()
            deserialize.assert_not_called()
            assert len(statements) == 1
            assert statements[0].lstrip().upper().startswith("SELECT")

    with create_session(scoped=False) as session:
        first = SerializedDagModel.get(dag_id, session=session)
        version, digest, timestamp = first.dag_version_id, first.dag_hash, first.last_updated
        assert bool(first._data_compressed) == initial_storage
    if initial_storage == final_storage:
        initial = lookup()
    else:
        with create_session(scoped=False) as session:
            initial = bag.get_dag(version, session=session)
    assert initial.fileloc == "first.py"
    check_hit(initial)

    dag.fileloc = "moved.py"
    monkeypatch.setattr(serialized_dag, "_COMPRESS_SERIALIZED_DAGS", final_storage)
    written = timestamp + timedelta(hours=hours)
    with time_machine.travel(written, tick=False), create_session(scoped=False) as writer:
        assert SerializedDagModel.write_dag(
            LazyDeserializedDAG.from_dag(dag), bundle_name="testing", session=writer
        )
    with create_session(scoped=False) as session:
        current = SerializedDagModel.get(dag_id, session=session)
        assert (current.dag_version_id, current.dag_hash, current.last_updated) == (version, digest, written)
        assert bool(current._data_compressed) == final_storage
        assert current.dag.fileloc == "moved.py"

    refreshed = lookup()
    assert refreshed.fileloc == "moved.py"
    check_hit(refreshed)
    with create_session(scoped=False) as session:
        assert bag.get_dag(version, session=session) is refreshed
