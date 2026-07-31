from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from typing import Any

from chembl import db, storage
from chembl.config import settings

_HEADER_ALIASES = {"collection_date": "assay_date"}
_FIELDS = (
    "compound_id",
    "compound_name",
    "molecular_weight",
    "logp",
    "ic50_nm",
    "assay_date",
    "lab_id",
)
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _normalize_header(name: str) -> str:
    key = name.strip().lower()
    return _HEADER_ALIASES.get(key, key)


def _to_float(value: str | None) -> float | None:
    if value is None:
        return None
    text = value.strip()
    if not text or text.upper() == "N/A":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _to_date(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    return text if _DATE_RE.match(text) else None


def parse_csv(text: str) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(text))
    rows: list[dict[str, Any]] = []
    for raw_row in reader:
        normalized = {
            _normalize_header(key): (value.strip() if isinstance(value, str) else value)
            for key, value in raw_row.items()
            if key is not None
        }
        rows.append({field: normalized.get(field) for field in _FIELDS})
    return rows


@dataclass(frozen=True)
class Validation:
    is_valid: bool
    reason: str | None


def validate(row: dict[str, Any]) -> Validation:
    name = (row.get("compound_name") or "").strip()
    if not name:
        return Validation(False, "missing_name")
    ic50 = _to_float(row.get("ic50_nm"))
    if ic50 is None or ic50 <= 0:
        return Validation(False, "invalid_ic50")
    if _to_float(row.get("molecular_weight")) is None:
        return Validation(False, "invalid_molecular_weight")
    return Validation(True, None)


def _resolve_names(dsn: str, names: set[str]) -> dict[str, tuple[int, str]]:
    if not names:
        return {}
    upper = list({name.upper() for name in names})
    with db.connection(dsn) as conn, conn.cursor() as cursor:
        cursor.execute(
            "SELECT UPPER(md.pref_name), md.molregno, md.chembl_id "
            "FROM raw.molecule_dictionary md "
            "JOIN core.molecule cm ON cm.molregno = md.molregno "
            "WHERE UPPER(md.pref_name) = ANY(%s)",
            (upper,),
        )
        return {row[0]: (row[1], row[2]) for row in cursor.fetchall()}


def load_inputs(dsn: str | None = None, store: Any = None) -> dict[str, int]:
    from psycopg2.extras import execute_values

    dsn = dsn or settings.dwh_dsn
    store = store or storage.S3Storage(prefix=settings.input_s3_prefix)

    keys = sorted(k for k in store.list_keys(store.prefix + "/") if k.endswith(".csv"))
    raw_rows: list[tuple[Any, ...]] = []
    valid_rows: list[tuple[str | None, str]] = []
    for key in keys:
        source_file = key.rsplit("/", 1)[-1]
        for row in parse_csv(store.get_bytes(key).decode("utf-8")):
            check = validate(row)
            raw_rows.append(
                (
                    source_file,
                    row.get("compound_id"),
                    row.get("compound_name"),
                    _to_float(row.get("molecular_weight")),
                    _to_float(row.get("logp")),
                    _to_float(row.get("ic50_nm")),
                    _to_date(row.get("assay_date")),
                    row.get("lab_id"),
                    check.is_valid,
                    check.reason,
                )
            )
            if check.is_valid:
                valid_rows.append((row.get("compound_id"), (row["compound_name"] or "").strip()))

    resolution = _resolve_names(dsn, {name for _, name in valid_rows})
    resolved_rows: list[tuple[str | None, str, int, str]] = []
    seen: set[str | None] = set()
    unresolved = 0
    for compound_id, name in valid_rows:
        hit = resolution.get(name.upper())
        if hit is None:
            unresolved += 1
            continue
        if compound_id in seen:
            continue
        seen.add(compound_id)
        resolved_rows.append((compound_id, name, hit[0], hit[1]))

    with db.connection(dsn) as conn, conn.cursor() as cursor:
        cursor.execute("TRUNCATE raw.input_compounds")
        cursor.execute("TRUNCATE core.input_molecule")
        execute_values(
            cursor,
            "INSERT INTO raw.input_compounds (source_file, compound_id, compound_name, "
            "molecular_weight, logp, ic50_nm, assay_date, lab_id, is_valid, invalid_reason) "
            "VALUES %s",
            raw_rows,
        )
        if resolved_rows:
            execute_values(
                cursor,
                "INSERT INTO core.input_molecule (compound_id, compound_name, molregno, chembl_id) "
                "VALUES %s",
                resolved_rows,
            )

    return {
        "files": len(keys),
        "rows": len(raw_rows),
        "valid": len(valid_rows),
        "invalid": len(raw_rows) - len(valid_rows),
        "resolved": len(resolved_rows),
        "unresolved": unresolved,
    }
