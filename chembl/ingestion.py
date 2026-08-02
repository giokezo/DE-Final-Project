from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from chembl import db


@dataclass(frozen=True)
class TableSpec:
    source: str
    columns: tuple[str, ...]


TABLE_SPECS: dict[str, TableSpec] = {
    "raw.chembl_id_lookup": TableSpec(
        source="chembl_id_lookup",
        columns=("chembl_id", "entity_type", "entity_id", "status"),
    ),
    "raw.molecule_dictionary": TableSpec(
        source="molecule_dictionary",
        columns=("molregno", "chembl_id", "pref_name", "molecule_type"),
    ),
    "raw.compound_properties": TableSpec(
        source="compound_properties",
        columns=(
            "molregno",
            "mw_freebase",
            "alogp",
            "psa",
            "cx_logp",
            "molecular_species",
            "full_mwt",
            "aromatic_rings",
            "heavy_atoms",
        ),
    ),
    "raw.compound_structures": TableSpec(
        source="compound_structures",
        columns=("molregno", "canonical_smiles", "standard_inchi_key"),
    ),
}


def _available_columns(sqlite_conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in sqlite_conn.execute(f"PRAGMA table_info({table})").fetchall()}


def read_source_table(sqlite_conn: sqlite3.Connection, spec: TableSpec) -> Iterator[tuple]:
    available = _available_columns(sqlite_conn, spec.source)
    columns = ", ".join(
        column if column in available else f"NULL AS {column}" for column in spec.columns
    )
    cursor = sqlite_conn.execute(f"SELECT {columns} FROM {spec.source}")
    yield from cursor


def load_table(cursor: Any, table: str, columns: tuple[str, ...], rows: Iterator[tuple]) -> int:
    from psycopg2.extras import execute_values

    cursor.execute(f"TRUNCATE TABLE {table}")
    count = 0

    def counted() -> Iterator[tuple]:
        nonlocal count
        for row in rows:
            count += 1
            yield tuple(row)

    insert = f"INSERT INTO {table} ({', '.join(columns)}) VALUES %s"
    execute_values(cursor, insert, counted(), page_size=5000)
    return count


def ingest_dump(sqlite_path: str, dsn: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    sqlite_conn = sqlite3.connect(sqlite_path)
    try:
        with db.connection(dsn) as conn, conn.cursor() as cursor:
            for target, spec in TABLE_SPECS.items():
                rows = read_source_table(sqlite_conn, spec)
                counts[target] = load_table(cursor, target, spec.columns, rows)
    finally:
        sqlite_conn.close()
    return counts
