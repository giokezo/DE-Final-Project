from chembl.core import CORE_COLUMNS, build_insert_sql

REQUIRED_DIM_PROPS = {
    "mw_freebase",
    "alogp",
    "psa",
    "cx_logp",
    "molecular_species",
    "full_mwt",
    "aromatic_rings",
    "heavy_atoms",
}


def test_core_columns_include_all_required_dim_properties():
    assert REQUIRED_DIM_PROPS.issubset(set(CORE_COLUMNS))


def test_core_columns_include_identity_and_structure():
    for column in ("molregno", "chembl_id", "molecule_type", "canonical_smiles"):
        assert column in CORE_COLUMNS


def test_insert_sql_filters_to_structures_only_universe():
    sql = build_insert_sql()
    assert "raw.compound_structures cs" in sql
    assert "cs.canonical_smiles IS NOT NULL" in sql
    assert "INSERT INTO core.molecule" in sql


def test_insert_sql_selects_one_expression_per_column():
    sql = build_insert_sql()
    select_clause = sql.split("SELECT ", 1)[1].split("\nFROM", 1)[0]
    assert select_clause.count(",") == len(CORE_COLUMNS) - 1
