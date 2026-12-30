"""Exercise the retained row and subsequent task reads with a separate writer."""

from __future__ import annotations

import argparse
import csv
import itertools
import os
import sys
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


def run(overlay, path, output, repopulate):
    from airflow import models, settings
    from airflow.api_fastapi.core_api.routes.public import tasks
    from airflow.models import dagbag, serialized_dag
    from airflow.models.base import Base
    from airflow.models.dag import DagModel
    from airflow.models.dagbundle import DagBundleModel
    from airflow.providers.standard.operators.empty import EmptyOperator
    from airflow.sdk import DAG
    from airflow.sdk.importers import DagSourceCode
    from airflow.serialization.serialized_objects import LazyDeserializedDAG
    from airflow.utils.session import create_session

    for module in (settings, tasks, dagbag, serialized_dag):
        if not Path(module.__file__).resolve().is_relative_to(overlay):
            raise RuntimeError(f"Wrong module location for {module.__name__}")
    engine = settings.engine
    if engine.dialect.name != "sqlite" or engine.url.database != str(path):
        raise RuntimeError("Expected a private SQLite database")
    Model = serialized_dag.SerializedDagModel

    def write(dag_id, compressed, change=None):
        with DAG(dag_id, schedule=None) as draft:
            EmptyOperator(task_id="task", owner="after" if change == "owner" else "before")
        moved = change == "move"
        draft.fileloc = "moved.py" if moved else "first.py"
        with (
            patch.object(serialized_dag, "_COMPRESS_SERIALIZED_DAGS", bool(compressed)),
            create_session(scoped=False) as writer,
        ):
            wrote = Model.write_dag(
                LazyDeserializedDAG.from_dag(draft),
                bundle_name="second" if moved else "first",
                session=writer,
                dag_source_code=DagSourceCode("pass", "python"),
            )
            if not wrote:
                raise AssertionError("Fixture write was skipped")
            writer.flush()
            row = Model.get(dag_id, session=writer)
            if bool(row._data_compressed) != bool(compressed):
                raise AssertionError("Wrong storage mode after writing")
            return row.dag_version_id, row.dag_hash

    def read_eight(row):
        with patch.object(serialized_dag, "zlib", autospec=True) as local:
            local.decompress.side_effect = zlib.decompress
            data = row.data
            if data is None:
                raise AssertionError("Missing payload")
            for _ in range(7):
                if row.data is not data:
                    raise AssertionError("Decoded object changed on a warm read")
            return local.decompress.call_count

    def bag():
        return dagbag.CachedDBDagBag(cache_size=16, cache_ttl=3600, stats_prefix="api_server.dag_bag")

    def check(dag_id, change, reload, initial, final):
        def get(session, cache, explicit=False):
            if change == "owner":
                return tasks.get_task(
                    dag_id, "task", session, cache, version_number=1 if explicit else None
                ).owner
            if explicit:
                return cache.get_dag(version, session=session).fileloc
            return cache.get_latest_version_of_dag(dag_id, session=session).fileloc

        def fresh(cache, explicit=False):
            with create_session(scoped=False) as reader:
                return get(reader, cache, explicit)

        version, old_hash = write(dag_id, initial)
        empty, warm = bag(), bag()
        if fresh(warm) != ("before" if change == "owner" else "first.py"):
            raise AssertionError("Pre-warm did not observe the initial write")
        with create_session(scoped=False) as reader:
            row = Model.get(dag_id, session=reader)
            previous = row._data, row._data_compressed
            first_decodes = read_eight(row)
            reader.commit()
            new_version, new_hash = write(dag_id, final, change)
            if version != new_version or (old_hash == new_hash) != (change == "move"):
                raise AssertionError("Expected an in-place rewrite with a new hash only for owner changes")
            if reload == "expire":
                reader.expire(row)
            elif reload == "repopulate":
                from sqlalchemy import select

                stmt = select(Model).where(Model.dag_id == dag_id).execution_options(populate_existing=True)
                result = reader.scalar(stmt)
                if result is not row:
                    raise AssertionError("Expected the existing identity")
            else:
                reader.refresh(row)
            if row.dag_hash != new_hash or bool(row._data_compressed) != bool(final):
                raise AssertionError("Reload did not fetch the replacement row")
            if reload == "repopulate" and previous == (row._data, row._data_compressed):
                raise AssertionError("The repopulation query must replace the mapped payload")
            final_decodes = read_eight(row)
            retained = row.dag.get_task("task").owner if change == "owner" else row.dag.fileloc
            latest = get(reader, empty)
        return (
            change,
            reload,
            initial,
            final,
            first_decodes,
            final_decodes,
            retained,
            latest,
            fresh(empty, True),
            fresh(empty),
            fresh(bag()),
            fresh(warm),
        )

    try:
        models.import_all_models()
        Base.metadata.create_all(engine)
        modes = ("refresh", "expire", "repopulate") if repopulate else ("refresh", "expire")
        matrix = list(itertools.product(("owner", "move"), modes, (0, 1), (0, 1)))
        with create_session(scoped=False) as session:
            session.add_all([DagBundleModel(name="first"), DagBundleModel(name="second")])
            session.flush()
            for i in range(len(matrix)):
                session.add(DagModel(dag_id=f"read_{i}", bundle_name="first"))
        with output.open("x", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(
                "change reload initial final before_decodes after_decodes retained latest explicit next_latest uncached prewarmed".split()
            )
            for i, case in enumerate(matrix):
                writer.writerow(check(f"read_{i}", *case))
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("overlay", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repopulate", action="store_true", help="also reload through populate_existing")
    args = parser.parse_args()
    overlay = args.overlay.resolve(strict=True)
    sys.path.insert(0, str(overlay))
    for name in list(os.environ):
        if name.startswith(("AIRFLOW_", "_AIRFLOW_")):
            del os.environ[name]
    with TemporaryDirectory() as home:
        path = Path(home).resolve() / "refresh.db"
        os.environ.update(
            AIRFLOW_HOME=home,
            AIRFLOW__CORE__LOAD_EXAMPLES="False",
            AIRFLOW__DATABASE__SQL_ALCHEMY_CONN=f"sqlite:///{path}",
        )
        run(overlay, path, args.output.resolve(), args.repopulate)


if __name__ == "__main__":
    main()
