from __future__ import annotations

import random
from collections.abc import Sequence

from chembl import db


def random_sample(available: Sequence[int], count: int, seed: int) -> list[int]:
    pool = list(available)
    rng = random.Random(seed)
    return sorted(rng.sample(pool, min(count, len(pool))))


def from_chembl_ids(dsn: str, chembl_ids: Sequence[str], available: Sequence[int]) -> list[int]:
    if not chembl_ids:
        return []
    available_set = set(available)
    with db.connection(dsn) as conn, conn.cursor() as cursor:
        cursor.execute(
            "SELECT molregno FROM core.molecule WHERE chembl_id = ANY(%s)",
            (list(chembl_ids),),
        )
        molregnos = [row[0] for row in cursor.fetchall()]
    return sorted(molregno for molregno in molregnos if molregno in available_set)


def from_input_table(dsn: str, available: Sequence[int]) -> list[int]:
    available_set = set(available)
    with db.connection(dsn) as conn, conn.cursor() as cursor:
        cursor.execute("SELECT DISTINCT molregno FROM core.input_molecule")
        molregnos = [row[0] for row in cursor.fetchall()]
    return sorted(molregno for molregno in molregnos if molregno in available_set)


def select_sources(
    available: Sequence[int],
    mode: str,
    count: int,
    seed: int,
    dsn: str | None = None,
    chembl_ids: Sequence[str] | None = None,
) -> list[int]:
    if mode == "random":
        return random_sample(available, count, seed)
    if mode == "list":
        if dsn is None:
            raise ValueError("list input mode requires a dsn")
        return from_chembl_ids(dsn, chembl_ids or [], available)
    if mode == "csv":
        if dsn is None:
            raise ValueError("csv input mode requires a dsn")
        return from_input_table(dsn, available)
    raise ValueError(f"unknown input mode: {mode!r}")
