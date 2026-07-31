from __future__ import annotations

import logging

import pendulum
from airflow.models.dag import DAG
from airflow.operators.python import PythonOperator

from chembl.config import settings
from chembl.notifications import notify_failure

log = logging.getLogger(__name__)


def ingest_inputs() -> None:
    from chembl.input_ingestion import load_inputs

    result = load_inputs(settings.dwh_dsn)
    log.info("inputs ingested and validated: %s", result)


def compute_similarity() -> None:
    from chembl.similarity import run_similarity

    result = run_similarity(settings.dwh_dsn)
    log.info("similarity computed: %s", result)


def populate_data_mart() -> None:
    from chembl.datamart import build_datamart

    result = build_datamart(settings.dwh_dsn)
    log.info("data mart populated: %s", result)


def build_pivot_view() -> None:
    from chembl.views import build_pivot_view as build

    sources = build(settings.dwh_dsn)
    log.info("pivot view built for %d source molecules", len(sources))


with DAG(
    dag_id="chembl_similarity",
    description="Compute Tanimoto similarity and top-10 matches for the input molecule set",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    tags=["chembl", "similarity"],
    default_args={"on_failure_callback": notify_failure},
) as dag:
    inputs = PythonOperator(task_id="ingest_inputs", python_callable=ingest_inputs)
    similarity = PythonOperator(task_id="compute_similarity", python_callable=compute_similarity)
    mart = PythonOperator(task_id="populate_data_mart", python_callable=populate_data_mart)
    pivot = PythonOperator(task_id="build_pivot_view", python_callable=build_pivot_view)

    inputs >> similarity >> mart >> pivot
