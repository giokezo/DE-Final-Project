from __future__ import annotations

import logging

import pendulum
from airflow.models.dag import DAG
from airflow.operators.python import PythonOperator

from chembl.config import settings
from chembl.notifications import notify_failure

log = logging.getLogger(__name__)


def compute_similarity() -> None:
    from chembl.similarity import run_similarity

    result = run_similarity(settings.dwh_dsn)
    log.info("similarity computed: %s", result)


with DAG(
    dag_id="chembl_similarity",
    description="Compute Tanimoto similarity and top-10 matches for the input molecule set",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    tags=["chembl", "similarity"],
    default_args={"on_failure_callback": notify_failure},
) as dag:
    PythonOperator(task_id="compute_similarity", python_callable=compute_similarity)
