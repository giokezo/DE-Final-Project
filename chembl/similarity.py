from __future__ import annotations

import io
from collections.abc import Sequence
from typing import Any

from chembl import input_set, storage
from chembl.config import settings


def load_fingerprints(store: Any, prefix: str) -> tuple[list[int], list[str], list[Any]]:
    import pyarrow.parquet as pq
    from rdkit.DataStructs import ExplicitBitVect

    molregnos: list[int] = []
    chembl_ids: list[str] = []
    bitvects: list[Any] = []
    for key in sorted(store.list_keys(prefix)):
        table = pq.read_table(io.BytesIO(store.get_bytes(key)))
        molregnos.extend(table.column("molregno").to_pylist())
        chembl_ids.extend(table.column("chembl_id").to_pylist())
        bitvects.extend(ExplicitBitVect(blob) for blob in table.column("fp").to_pylist())
    return molregnos, chembl_ids, bitvects


def top_k_with_tie_flag(scored: Sequence[tuple[int, str, float]], k: int) -> list[dict[str, Any]]:
    ordered = sorted(scored, key=lambda row: row[2], reverse=True)
    top = ordered[:k]
    if not top:
        return []
    last_score = top[-1][2]
    total_at_last = sum(1 for row in ordered if row[2] == last_score)
    included_at_last = sum(1 for row in top if row[2] == last_score)
    has_duplicates = total_at_last > included_at_last
    return [
        {
            "target_molregno": molregno,
            "target_chembl_id": chembl_id,
            "similarity": score,
            "has_duplicates_of_last_largest_score": has_duplicates and score == last_score,
        }
        for molregno, chembl_id, score in top
    ]


def _write_full_table(
    store: Any, source_chembl_id: str, rows: list[tuple[int, str, float]]
) -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq

    table = pa.table(
        {
            "target_molregno": pa.array([row[0] for row in rows], pa.int64()),
            "target_chembl_id": pa.array([row[1] for row in rows], pa.string()),
            "similarity": pa.array([row[2] for row in rows], pa.float64()),
        }
    )
    buffer = io.BytesIO()
    pq.write_table(table, buffer)
    store.put_bytes(store.key("similarity", f"{source_chembl_id}.parquet"), buffer.getvalue())


def _write_top10(store: Any, rows: list[dict[str, Any]]) -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq

    table = pa.table(
        {
            "source_molregno": pa.array([r["source_molregno"] for r in rows], pa.int64()),
            "source_chembl_id": pa.array([r["source_chembl_id"] for r in rows], pa.string()),
            "target_molregno": pa.array([r["target_molregno"] for r in rows], pa.int64()),
            "target_chembl_id": pa.array([r["target_chembl_id"] for r in rows], pa.string()),
            "similarity": pa.array([r["similarity"] for r in rows], pa.float64()),
            "has_duplicates_of_last_largest_score": pa.array(
                [r["has_duplicates_of_last_largest_score"] for r in rows], pa.bool_()
            ),
        }
    )
    buffer = io.BytesIO()
    pq.write_table(table, buffer)
    store.put_bytes(store.key("top10", "top10.parquet"), buffer.getvalue())


def run_similarity(dsn: str | None = None, store: Any = None) -> dict[str, int]:
    from rdkit import DataStructs

    dsn = dsn or settings.dwh_dsn
    store = store or storage.S3Storage()

    molregnos, chembl_ids, bitvects = load_fingerprints(store, store.key("fingerprints") + "/")
    position = {molregno: index for index, molregno in enumerate(molregnos)}

    sources = input_set.select_sources(
        molregnos, settings.input_mode, settings.source_count, settings.random_seed, dsn=dsn
    )

    top10_rows: list[dict[str, Any]] = []
    for source_molregno in sources:
        index = position[source_molregno]
        source_chembl_id = chembl_ids[index]
        scores = DataStructs.BulkTanimotoSimilarity(bitvects[index], bitvects)
        full = [
            (molregnos[i], chembl_ids[i], scores[i])
            for i in range(len(bitvects))
            if molregnos[i] != source_molregno
        ]
        _write_full_table(store, source_chembl_id, full)
        for row in top_k_with_tie_flag(full, settings.top_n):
            row["source_molregno"] = source_molregno
            row["source_chembl_id"] = source_chembl_id
            top10_rows.append(row)

    _write_top10(store, top10_rows)
    return {"sources": len(sources), "targets": len(bitvects), "top10_rows": len(top10_rows)}
