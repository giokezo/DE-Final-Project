from __future__ import annotations

import io
from typing import Any

from chembl import db, storage
from chembl.config import settings

DIM_COLUMNS: tuple[str, ...] = (
    "molregno",
    "chembl_id",
    "molecule_type",
    "mw_freebase",
    "alogp",
    "psa",
    "cx_logp",
    "molecular_species",
    "full_mwt",
    "aromatic_rings",
    "heavy_atoms",
)

_DIM_SOURCE: dict[str, str] = {
    "molregno": "md.molregno",
    "chembl_id": "md.chembl_id",
    "molecule_type": "md.molecule_type",
    "mw_freebase": "cp.mw_freebase",
    "alogp": "cp.alogp",
    "psa": "cp.psa",
    "cx_logp": "cp.cx_logp",
    "molecular_species": "cp.molecular_species",
    "full_mwt": "cp.full_mwt",
    "aromatic_rings": "cp.aromatic_rings",
    "heavy_atoms": "cp.heavy_atoms",
}


def build_dim_sql() -> str:
    columns = ", ".join(DIM_COLUMNS)
    selects = ", ".join(_DIM_SOURCE[column] for column in DIM_COLUMNS)
    return (
        f"INSERT INTO mart.dim_molecule ({columns})\n"
        f"SELECT {selects}\n"
        "FROM raw.molecule_dictionary md\n"
        "LEFT JOIN raw.compound_properties cp ON cp.molregno = md.molregno\n"
        "WHERE md.molregno = ANY(%s)"
    )


def read_top10(store: Any) -> list[dict[str, Any]]:
    import pyarrow.parquet as pq

    data = store.get_bytes(store.key("top10", "top10.parquet"))
    return pq.read_table(io.BytesIO(data)).to_pylist()


def build_datamart(dsn: str | None = None, store: Any = None) -> dict[str, int]:
    from psycopg2.extras import execute_values

    dsn = dsn or settings.dwh_dsn
    store = store or storage.S3Storage()

    rows = read_top10(store)
    referenced = sorted(
        {row["source_molregno"] for row in rows} | {row["target_molregno"] for row in rows}
    )
    fact_rows = [
        (
            row["source_molregno"],
            row["target_molregno"],
            row["similarity"],
            row["has_duplicates_of_last_largest_score"],
        )
        for row in rows
    ]

    with db.connection(dsn) as conn, conn.cursor() as cursor:
        cursor.execute("TRUNCATE mart.fact_similarity")
        cursor.execute("TRUNCATE mart.dim_molecule CASCADE")
        cursor.execute(build_dim_sql(), (referenced,))
        dim_count = cursor.rowcount
        execute_values(
            cursor,
            "INSERT INTO mart.fact_similarity "
            "(source_molregno, target_molregno, similarity, has_duplicates_of_last_largest_score) "
            "VALUES %s",
            fact_rows,
        )

    return {
        "dim_molecules": dim_count,
        "fact_rows": len(fact_rows),
        "referenced": len(referenced),
    }
