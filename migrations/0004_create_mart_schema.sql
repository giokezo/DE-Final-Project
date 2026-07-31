-- depends: 0003_create_input_tables

CREATE SCHEMA IF NOT EXISTS mart;

CREATE TABLE IF NOT EXISTS mart.dim_molecule (
    molregno          BIGINT PRIMARY KEY,
    chembl_id         VARCHAR(20) NOT NULL,
    molecule_type     VARCHAR(50),
    mw_freebase       DOUBLE PRECISION,
    alogp             DOUBLE PRECISION,
    psa               DOUBLE PRECISION,
    cx_logp           DOUBLE PRECISION,
    molecular_species VARCHAR(50),
    full_mwt          DOUBLE PRECISION,
    aromatic_rings    INTEGER,
    heavy_atoms       INTEGER
);

CREATE TABLE IF NOT EXISTS mart.fact_similarity (
    id                                   BIGSERIAL PRIMARY KEY,
    source_molregno                      BIGINT NOT NULL REFERENCES mart.dim_molecule (molregno),
    target_molregno                      BIGINT NOT NULL REFERENCES mart.dim_molecule (molregno),
    similarity                           DOUBLE PRECISION NOT NULL,
    has_duplicates_of_last_largest_score BOOLEAN NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_fact_similarity_source ON mart.fact_similarity (source_molregno);
CREATE INDEX IF NOT EXISTS ix_fact_similarity_target ON mart.fact_similarity (target_molregno);
