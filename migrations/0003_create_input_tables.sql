-- depends: 0002_create_core_schema

CREATE TABLE IF NOT EXISTS raw.input_compounds (
    id               BIGSERIAL PRIMARY KEY,
    source_file      TEXT NOT NULL,
    compound_id      TEXT,
    compound_name    TEXT,
    molecular_weight DOUBLE PRECISION,
    logp             DOUBLE PRECISION,
    ic50_nm          DOUBLE PRECISION,
    assay_date       DATE,
    lab_id           TEXT,
    is_valid         BOOLEAN NOT NULL,
    invalid_reason   TEXT
);

CREATE TABLE IF NOT EXISTS core.input_molecule (
    compound_id   TEXT PRIMARY KEY,
    compound_name TEXT NOT NULL,
    molregno      BIGINT NOT NULL,
    chembl_id     VARCHAR(20) NOT NULL
);
