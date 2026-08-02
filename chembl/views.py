from __future__ import annotations

from chembl import db
from chembl.config import settings


def build_pivot_view(
    dsn: str | None = None,
    n_sources: int = 10,
    sources: list[str] | None = None,
) -> list[str]:
    from psycopg2 import sql

    dsn = dsn or settings.dwh_dsn
    with db.connection(dsn) as conn, conn.cursor() as cursor:
        if sources is None:
            cursor.execute(
                "SELECT chembl_id FROM ("
                "SELECT DISTINCT s.chembl_id FROM mart.fact_similarity f "
                "JOIN mart.dim_molecule s ON s.molregno = f.source_molregno"
                ") distinct_sources ORDER BY random() LIMIT %s",
                (n_sources,),
            )
            sources = [row[0] for row in cursor.fetchall()]

        cell = sql.SQL("MAX(CASE WHEN s.chembl_id = {value} THEN f.similarity END) AS {col}")
        columns = [sql.SQL("t.chembl_id AS target_chembl_id")]
        for cid in sources:
            columns.append(cell.format(value=sql.Literal(cid), col=sql.Identifier(cid)))

        cursor.execute("DROP VIEW IF EXISTS mart.v_similarity_pivot")
        query = sql.SQL(
            "CREATE VIEW mart.v_similarity_pivot AS "
            "SELECT {columns} "
            "FROM mart.fact_similarity f "
            "JOIN mart.dim_molecule s ON s.molregno = f.source_molregno "
            "JOIN mart.dim_molecule t ON t.molregno = f.target_molregno "
            "WHERE s.chembl_id IN ({values}) "
            "GROUP BY t.chembl_id"
        ).format(
            columns=sql.SQL(", ").join(columns),
            values=sql.SQL(", ").join(sql.Literal(source) for source in sources),
        )
        cursor.execute(query)

    return sources
