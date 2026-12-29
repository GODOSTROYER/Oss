"""Check version consistency when a retained ORM object has stale decoded data."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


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

    def run(dag_id, load, latest_first):
        bag = dagbag.CachedDBDagBag(
            cache_size=64, cache_ttl=3600, stats_prefix="api_server.dag_bag"
        )

        def get(version=None):
            with create_session(scoped=False) as session:
                task = tasks.get_task(
                    dag_id, "task", session, bag, version_number=version
                )
                return task.owner

        version, old_hash = write(dag_id, "before")
        assert get() == "before"
        with create_session(scoped=False) as session:
            row = serialized_dag.SerializedDagModel.get(dag_id, session=session)
            assert row.dag.get_task("task").owner == "before"
            session.commit()
            same_version, new_hash = write(dag_id, "after")
            assert version == same_version and old_hash != new_hash
            session.expire(row)
            assert row.dag_hash == new_hash
            stale = row.dag.get_task("task").owner
            if latest_first:
                assert get() == "after"
            if load == "explicit":
                retained = bag.get_dag(version, session=session)
            elif load == "writable":
                retained = bag.get_latest_version_of_dag(dag_id, session=session)
            else:
                raise ValueError(load)
            old_response = retained.get_task("task").owner
        latest = get()
        explicit = get(1)
        bag._revalidation_interval = 0
        forced = get(1)
        bag.clear_cache()
        control = get(1)
        print(
            f"{side} {load} latest_first={latest_first} stale_row={stale} retained={old_response} "
            f"latest={latest} explicit={explicit} forced={forced} cleared={control}",
            flush=True,
        )
        assert control == latest == "after"
        return old_response == explicit == forced == "after"

    try:
        models.import_all_models()
        Base.metadata.create_all(engine)
        cases = [
            (f"retained_{load}_{i}", load, first)
            for load in ("explicit", "writable")
            for i, first in enumerate((True, False))
        ]
        with create_session(scoped=False) as session:
            session.add(DagBundleModel(name="source"))
            session.flush()
            for dag_id, _, _ in cases:
                session.add(DagModel(dag_id=dag_id, bundle_name="source"))
        fresh = [run(*case) for case in cases]
        if side == "after" and not all(fresh):
            raise AssertionError(
                "A stale task escaped through a retained row or a later fresh request"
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
        database = Path(home).resolve() / "retained.db"
        os.environ.update(
            AIRFLOW_HOME=home,
            AIRFLOW__CORE__LOAD_EXAMPLES="False",
            AIRFLOW__DATABASE__SQL_ALCHEMY_CONN=f"sqlite:///{database}",
        )
        check(overlay, side, database)


if __name__ == "__main__":
    main()
