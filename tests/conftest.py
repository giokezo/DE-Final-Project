from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

INTEGRATION_DSN = os.environ.get(
    "CHEMBL_TEST_DSN", "postgresql://airflow:airflow@localhost:5432/chembl_dwh_test"
)

_TRUNCATE = (
    "TRUNCATE mart.fact_similarity",
    "TRUNCATE mart.dim_molecule CASCADE",
    "TRUNCATE core.molecule, core.input_molecule",
    "TRUNCATE raw.chembl_id_lookup, raw.molecule_dictionary, "
    "raw.compound_properties, raw.compound_structures, raw.input_compounds",
)


@pytest.fixture(scope="session")
def dwh_dsn() -> str:
    try:
        import psycopg2

        psycopg2.connect(INTEGRATION_DSN).close()
    except Exception:
        pytest.skip("DWH not reachable — skipping integration tests")

    from chembl.migrate import apply_migrations

    apply_migrations(INTEGRATION_DSN, "migrations")
    return INTEGRATION_DSN


@pytest.fixture
def clean_dwh(dwh_dsn: str) -> Iterator[str]:
    from chembl import db

    def _truncate() -> None:
        with db.connection(dwh_dsn) as conn, conn.cursor() as cursor:
            for statement in _TRUNCATE:
                cursor.execute(statement)

    _truncate()
    yield dwh_dsn
    _truncate()
