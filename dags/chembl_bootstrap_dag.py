from __future__ import annotations

import logging

import pendulum
from airflow.models.dag import DAG
from airflow.operators.python import PythonOperator

from chembl.config import settings
from chembl.notifications import notify_failure

log = logging.getLogger(__name__)


def apply_migrations() -> None:
    from chembl.migrate import apply_migrations as run

    run(settings.dwh_dsn, settings.migrations_path)
    log.info("migrations applied to %s", settings.dwh_dsn)


def ingest_chembl_dump() -> None:
    from chembl.ingestion import ingest_dump

    counts = ingest_dump(settings.chembl_sqlite_path, settings.dwh_dsn)
    log.info("ingested rows into raw layer: %s", counts)


def build_core_layer() -> None:
    from chembl.core import build_core

    rows = build_core(settings.dwh_dsn)
    log.info("core.molecule rows (structures-only universe): %s", rows)


with DAG(
    dag_id="chembl_bootstrap",
    description="One-time build: ingest the ChEMBL dump into raw and build the core layer",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    tags=["chembl", "bootstrap"],
    default_args={"on_failure_callback": notify_failure},
) as dag:
    migrations = PythonOperator(task_id="apply_migrations", python_callable=apply_migrations)
    ingest = PythonOperator(task_id="ingest_chembl_dump", python_callable=ingest_chembl_dump)
    core = PythonOperator(task_id="build_core_layer", python_callable=build_core_layer)

    migrations >> ingest >> core
