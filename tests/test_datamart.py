from chembl.datamart import DIM_COLUMNS, build_dim_sql

REQUIRED_PROPERTIES = {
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
}


def test_dim_includes_all_required_properties():
    assert REQUIRED_PROPERTIES.issubset(set(DIM_COLUMNS))


def test_dim_sql_targets_mart_and_filters_to_referenced():
    sql = build_dim_sql()
    assert "INSERT INTO mart.dim_molecule" in sql
    assert "LEFT JOIN raw.compound_properties" in sql
    assert "md.molregno = ANY(%s)" in sql


def test_dim_sql_selects_one_expression_per_column():
    sql = build_dim_sql()
    select_clause = sql.split("SELECT ", 1)[1].split("\nFROM", 1)[0]
    assert select_clause.count(",") == len(DIM_COLUMNS) - 1
