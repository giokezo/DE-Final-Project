from __future__ import annotations

from chembl import db

CORE_COLUMNS: tuple[str, ...] = (
    "molregno",
    "chembl_id",
    "molecule_type",
    "canonical_smiles",
    "standard_inchi_key",
    "mw_freebase",
    "alogp",
    "psa",
    "cx_logp",
    "molecular_species",
    "full_mwt",
    "aromatic_rings",
    "heavy_atoms",
)

_SOURCE_EXPRESSIONS: dict[str, str] = {
    "molregno": "md.molregno",
    "chembl_id": "md.chembl_id",
    "molecule_type": "md.molecule_type",
    "canonical_smiles": "cs.canonical_smiles",
    "standard_inchi_key": "cs.standard_inchi_key",
    "mw_freebase": "cp.mw_freebase",
    "alogp": "cp.alogp",
    "psa": "cp.psa",
    "cx_logp": "cp.cx_logp",
    "molecular_species": "cp.molecular_species",
    "full_mwt": "cp.full_mwt",
    "aromatic_rings": "cp.aromatic_rings",
    "heavy_atoms": "cp.heavy_atoms",
}


def build_insert_sql() -> str:
    columns = ", ".join(CORE_COLUMNS)
    selects = ", ".join(_SOURCE_EXPRESSIONS[column] for column in CORE_COLUMNS)
    return (
        f"INSERT INTO core.molecule ({columns})\n"
        f"SELECT {selects}\n"
        "FROM raw.compound_structures cs\n"
        "JOIN raw.molecule_dictionary md ON md.molregno = cs.molregno\n"
        "LEFT JOIN raw.compound_properties cp ON cp.molregno = cs.molregno\n"
        "WHERE cs.canonical_smiles IS NOT NULL AND cs.canonical_smiles <> ''"
    )


def build_core(dsn: str) -> int:
    with db.connection(dsn) as conn, conn.cursor() as cursor:
        cursor.execute("TRUNCATE TABLE core.molecule")
        cursor.execute(build_insert_sql())
        return cursor.rowcount
