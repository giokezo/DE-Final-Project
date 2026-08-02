from __future__ import annotations

import io
from collections.abc import Callable, Iterable, Iterator
from typing import Any

from chembl import db, storage
from chembl.config import settings

FingerprintFn = Callable[[str], bytes | None]

_rdkit_silenced = False


def _silence_rdkit_parse_errors() -> None:
    global _rdkit_silenced
    if not _rdkit_silenced:
        from rdkit import RDLogger

        RDLogger.DisableLog("rdApp.error")  # type: ignore[attr-defined]
        _rdkit_silenced = True


def _morgan_generator(radius: int, n_bits: int) -> Any:
    from rdkit.Chem import rdFingerprintGenerator

    return rdFingerprintGenerator.GetMorganGenerator(radius=radius, fpSize=n_bits)


def compute_fingerprint(smiles: str, radius: int, n_bits: int) -> bytes | None:
    from rdkit import Chem

    _silence_rdkit_parse_errors()
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    return _morgan_generator(radius, n_bits).GetFingerprint(mol).ToBinary()


def _default_fingerprint_fn() -> FingerprintFn:
    from rdkit import Chem

    _silence_rdkit_parse_errors()
    generator = _morgan_generator(settings.fingerprint_radius, settings.fingerprint_nbits)

    def fingerprint(smiles: str) -> bytes | None:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return None
        return generator.GetFingerprint(mol).ToBinary()

    return fingerprint


def iter_core_molecules(dsn: str) -> Iterator[tuple[int, str, str]]:
    with db.connection(dsn) as conn, conn.cursor(name="core_molecules") as cursor:
        cursor.itersize = 10000
        cursor.execute(
            "SELECT molregno, chembl_id, canonical_smiles FROM core.molecule ORDER BY molregno"
        )
        yield from cursor


def _write_shard(store: Any, index: int, rows: list[tuple[int, str, bytes]]) -> str:
    import pyarrow as pa
    import pyarrow.parquet as pq

    table = pa.table(
        {
            "molregno": pa.array([row[0] for row in rows], pa.int64()),
            "chembl_id": pa.array([row[1] for row in rows], pa.string()),
            "fp": pa.array([row[2] for row in rows], pa.binary()),
        }
    )
    buffer = io.BytesIO()
    pq.write_table(table, buffer)
    key = store.key("fingerprints", f"shard_{index:05d}.parquet")
    store.put_bytes(key, buffer.getvalue())
    return key


def build_shards(
    rows: Iterable[tuple[int, str, str]],
    store: Any,
    shard_size: int,
    fingerprint_fn: FingerprintFn,
) -> dict[str, int]:
    batch: list[tuple[int, str, bytes]] = []
    shards = 0
    written = 0
    skipped = 0

    def flush() -> None:
        nonlocal shards, written, batch
        if not batch:
            return
        _write_shard(store, shards, batch)
        shards += 1
        written += len(batch)
        batch = []

    for molregno, chembl_id, smiles in rows:
        fingerprint = fingerprint_fn(smiles)
        if fingerprint is None:
            skipped += 1
            continue
        batch.append((molregno, chembl_id, fingerprint))
        if len(batch) >= shard_size:
            flush()
    flush()

    return {"molecules": written, "skipped": skipped, "shards": shards}


def build_fingerprints(dsn: str | None = None, store: Any = None) -> dict[str, int]:
    dsn = dsn or settings.dwh_dsn
    store = store or storage.S3Storage()
    return build_shards(
        iter_core_molecules(dsn),
        store,
        settings.fingerprint_shard_size,
        _default_fingerprint_fn(),
    )
