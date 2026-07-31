from chembl.input_ingestion import _to_float, parse_csv, validate

CLEAN = (
    "compound_id,compound_name,molecular_weight,logp,ic50_nm,assay_date,lab_id\n"
    "CPD-001,Aspirin,180.16,1.19,2500.0,2024-01-15,LAB-A\n"
)

# batch_004 style: no logp column, empty name, ic50 = 0 and negative
DIRTY = (
    "compound_id,compound_name,molecular_weight,ic50_nm,assay_date,lab_id\n"
    "CPD-043,,284.74,920.0,2024-01-23,LAB-F\n"
    "CPD-047,Haloperidol,375.87,0,2024-01-24,LAB-F\n"
    "CPD-049,Olanzapine,312.43,-25.5,2024-01-24,LAB-F\n"
)

# batch_005 style: IC50_nM + collection_date aliases, N/A molecular_weight
ALIASED = (
    "compound_id,compound_name,molecular_weight,logp,IC50_nM,collection_date,lab_id\n"
    "CPD-053,Bupropion,N/A,3.21,490.0,2024-01-25,LAB-G\n"
)


def test_parse_normalizes_header_case_and_aliases():
    row = parse_csv(ALIASED)[0]
    assert row["ic50_nm"] == "490.0"
    assert row["assay_date"] == "2024-01-25"


def test_parse_handles_missing_logp_column():
    assert parse_csv(DIRTY)[0]["logp"] is None


def test_validate_flags_missing_name():
    assert validate(parse_csv(DIRTY)[0]).reason == "missing_name"


def test_validate_flags_nonpositive_ic50():
    rows = parse_csv(DIRTY)
    assert validate(rows[1]).reason == "invalid_ic50"
    assert validate(rows[2]).reason == "invalid_ic50"


def test_validate_flags_na_molecular_weight():
    assert validate(parse_csv(ALIASED)[0]).reason == "invalid_molecular_weight"


def test_validate_accepts_clean_row():
    assert validate(parse_csv(CLEAN)[0]).is_valid


def test_to_float_handles_na_blank_and_numbers():
    assert _to_float("N/A") is None
    assert _to_float("") is None
    assert _to_float("1.5") == 1.5
