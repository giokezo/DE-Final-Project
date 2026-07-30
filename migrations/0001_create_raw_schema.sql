CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.chembl_id_lookup (
    chembl_id   VARCHAR(20) PRIMARY KEY,
    entity_type VARCHAR(50),
    entity_id   BIGINT,
    status      VARCHAR(20)
);

CREATE TABLE IF NOT EXISTS raw.molecule_dictionary (
    molregno      BIGINT PRIMARY KEY,
    chembl_id     VARCHAR(20),
    pref_name     TEXT,
    molecule_type VARCHAR(50)
);

CREATE TABLE IF NOT EXISTS raw.compound_properties (
    molregno          BIGINT PRIMARY KEY,
    mw_freebase       DOUBLE PRECISION,
    alogp             DOUBLE PRECISION,
    psa               DOUBLE PRECISION,
    cx_logp           DOUBLE PRECISION,
    molecular_species VARCHAR(50),
    full_mwt          DOUBLE PRECISION,
    aromatic_rings    INTEGER,
    heavy_atoms       INTEGER
);

CREATE TABLE IF NOT EXISTS raw.compound_structures (
    molregno           BIGINT PRIMARY KEY,
    canonical_smiles   TEXT,
    standard_inchi_key VARCHAR(27)
);
