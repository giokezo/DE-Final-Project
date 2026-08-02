import sqlite3

from chembl.ingestion import TABLE_SPECS, read_source_table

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


def test_specs_cover_exactly_the_four_source_tables():
    sources = {spec.source for spec in TABLE_SPECS.values()}
    assert sources == {
        "chembl_id_lookup",
        "molecule_dictionary",
        "compound_properties",
        "compound_structures",
    }


def test_compound_properties_include_all_required_dim_fields():
    spec = TABLE_SPECS["raw.compound_properties"]
    assert REQUIRED_DIM_PROPS.issubset(set(spec.columns))


def test_read_source_table_selects_only_spec_columns_in_order():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE compound_structures "
        "(molregno INTEGER, canonical_smiles TEXT, standard_inchi_key TEXT, extra TEXT)"
    )
    conn.execute(
        "INSERT INTO compound_structures VALUES "
        "(1, 'CCO', 'KEY1', 'ignored'), (2, 'c1ccccc1', 'KEY2', 'ignored')"
    )
    conn.commit()

    rows = list(read_source_table(conn, TABLE_SPECS["raw.compound_structures"]))

    assert rows == [(1, "CCO", "KEY1"), (2, "c1ccccc1", "KEY2")]


def test_read_source_table_fills_missing_columns_with_null():
    # ChEMBL 37 dropped cx_logp and molecular_species from compound_properties.
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE compound_properties "
        "(molregno INTEGER, mw_freebase REAL, alogp REAL, psa REAL, full_mwt REAL, "
        "aromatic_rings INTEGER, heavy_atoms INTEGER)"
    )
    conn.execute("INSERT INTO compound_properties VALUES (1, 180.0, 1.3, 63.0, 180.0, 1, 13)")
    conn.commit()

    rows = list(read_source_table(conn, TABLE_SPECS["raw.compound_properties"]))

    # order: molregno, mw_freebase, alogp, psa, cx_logp, molecular_species, full_mwt, ...
    assert rows == [(1, 180.0, 1.3, 63.0, None, None, 180.0, 1, 13)]
