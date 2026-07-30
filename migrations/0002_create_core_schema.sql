-- depends: 0001_create_raw_schema

CREATE SCHEMA IF NOT EXISTS core;

CREATE TABLE IF NOT EXISTS core.molecule (
    molregno           BIGINT PRIMARY KEY,
    chembl_id          VARCHAR(20) NOT NULL,
    molecule_type      VARCHAR(50),
    canonical_smiles   TEXT NOT NULL,
    standard_inchi_key VARCHAR(27),
    mw_freebase        DOUBLE PRECISION,
    alogp              DOUBLE PRECISION,
    psa                DOUBLE PRECISION,
    cx_logp            DOUBLE PRECISION,
    molecular_species  VARCHAR(50),
    full_mwt           DOUBLE PRECISION,
    aromatic_rings     INTEGER,
    heavy_atoms        INTEGER,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_core_molecule_chembl_id ON core.molecule (chembl_id);
