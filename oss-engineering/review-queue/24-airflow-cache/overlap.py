"""Check the latest and explicit task readers during an in-place DAG rewrite.

Run once per check.sh overlay, passing the path to base or after. The base
reports observed behavior. The patched side must return fresh task metadata
whether or not an additional latest lookup precedes the version lookup.
"""

from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

TIMEOUT = 120


def check(overlay, side, database):
    from airflow import models, settings
    from airflow.api_fastapi.core_api.routes.public import tasks
    from airflow.models import dagbag, serialized_dag
    from airflow.models.base import Base
    from airflow.models.dag import DagModel
    from airflow.models.dagbundle import DagBundleModel
    from airflow.providers.standard.operators.empty import EmptyOperator
    from airflow.sdk import DAG
    from airflow.sdk.importers import DagSourceCode
    from airflow.serialization.serialized_objects import (
        DagSerialization,
        LazyDeserializedDAG,
    )
    from airflow.utils.session import create_session

    for module in (settings, tasks, dagbag, serialized_dag):
        if not Path(module.__file__).resolve().is_relative_to(overlay):
            raise RuntimeError(
                f"{module.__name__} did not load from the supplied overlay"
            )
    engine = settings.engine
    if engine.dialect.name != "sqlite" or engine.url.database != str(database):
        raise RuntimeError("Expected the private SQLite database")

    def write(dag_id, owner):
        with DAG(dag_id, schedule=None) as draft:
            EmptyOperator(task_id="task", owner=owner)
        with create_session(scoped=False) as session:
            wrote = serialized_dag.SerializedDagModel.write_dag(
                LazyDeserializedDAG.from_dag(draft),
                bundle_name="source",
                session=session,
                dag_source_code=DagSourceCode("pass", "python"),
            )
            if not wrote:
                raise AssertionError("Fixture write was skipped")
            session.flush()
            row = serialized_dag.SerializedDagModel.get(dag_id, session=session)
            return row.dag_version_id, row.dag_hash

    def run(dag_id, reread_latest):
        bag = dagbag.CachedDBDagBag(
            cache_size=64, cache_ttl=3600, stats_prefix="api_server.dag_bag"
        )
        window = bag._revalidation_interval
        if window <= 0:
            raise RuntimeError("Expected a positive version revalidation interval")

        def get(version=None):
            with create_session(scoped=False) as session:
                task = tasks.get_task(
                    dag_id, "task", session, bag, version_number=version
                )
                return task.owner

        version, old_hash = write(dag_id, "before")
        entered, resume = Event(), Event()
        decode = DagSerialization.from_dict

        def pause_first_decode(data):
            # The version reader has fetched its row and passed both cache checks.
            if not entered.is_set():
                entered.set()
                if not resume.wait(TIMEOUT):
                    raise TimeoutError("Version reader was not released")
            return decode(data)

        with (
            patch.object(
                DagSerialization, "from_dict", staticmethod(pause_first_decode)
            ),
            ThreadPoolExecutor(max_workers=1) as pool,
        ):
            pending = pool.submit(get, 1)
            try:
                if not entered.wait(TIMEOUT):
                    raise TimeoutError("Version reader did not reach deserialization")
                same_version, new_hash = write(dag_id, "after")
                if version != same_version or old_hash == new_hash:
                    raise AssertionError(
                        "Expected a changed payload under the same version"
                    )
                latest = get()
                if latest != "after":
                    raise AssertionError("Latest request missed the committed rewrite")
            finally:
                resume.set()
            pending.result(timeout=TIMEOUT)

        # The original reader may return its old snapshot. All following
        # requests use fresh sessions after both the write and the reader finish.
        if reread_latest:
            latest = get()
        if latest != "after":
            raise AssertionError("Repeated latest request missed the committed rewrite")
        explicit = get(1)
        bag._revalidation_interval = 0
        forced = get(1)
        scenario = "after-latest-read" if reread_latest else "immediate"
        print(
            f"{side} {scenario} latest={latest} explicit={explicit} forced={forced} window={window}",
            flush=True,
        )
        if forced != "after":
            raise AssertionError(
                "Forced version revalidation did not recover the new owner"
            )
        return explicit == "after"

    try:
        # A WAL writer can commit while the first request still holds a reader.
        with engine.connect() as conn:
            if conn.exec_driver_sql("PRAGMA journal_mode=WAL").scalar() != "wal":
                raise RuntimeError("SQLite WAL mode is required")
        models.import_all_models()
        Base.metadata.create_all(engine)
        cases = (("overlap_immediate", False), ("overlap_latest", True))
        with create_session(scoped=False) as session:
            session.add(DagBundleModel(name="source"))
            session.flush()
            for dag_id, _ in cases:
                session.add(DagModel(dag_id=dag_id, bundle_name="source"))
        fresh = [run(dag_id, reread_latest) for dag_id, reread_latest in cases]
        if side == "after" and not all(fresh):
            raise AssertionError(
                "A delayed version fill left stale task metadata in the candidate"
            )
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "overlay", type=Path, help="check.sh output directory ending in base or after"
    )
    args = parser.parse_args()
    side = args.overlay.name
    overlay = args.overlay.resolve()
    if (
        side not in {"base", "after"}
        or not (overlay / "airflow/models/dagbag.py").is_file()
    ):
        parser.error("Supply a check.sh overlay ending in base or after")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(overlay))
    for key in list(os.environ):
        if key.startswith(("AIRFLOW_", "_AIRFLOW_")):
            del os.environ[key]
    with TemporaryDirectory() as home:
        database = Path(home).resolve() / "overlap.db"
        os.environ.update(
            AIRFLOW_HOME=home,
            AIRFLOW__CORE__LOAD_EXAMPLES="False",
            AIRFLOW__DATABASE__SQL_ALCHEMY_CONN=f"sqlite:///{database}",
        )
        check(overlay, side, database)


if __name__ == "__main__":
    main()
