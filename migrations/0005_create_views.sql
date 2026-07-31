-- depends: 0004_create_mart_schema

-- 1. Average similarity score per source molecule (top-10 only; fact holds only top-10).
CREATE OR REPLACE VIEW mart.v_avg_similarity_per_source AS
SELECT s.chembl_id AS source_chembl_id,
       AVG(f.similarity) AS avg_similarity
FROM mart.fact_similarity f
JOIN mart.dim_molecule s ON s.molregno = f.source_molregno
GROUP BY s.chembl_id;

-- 2. Average deviation of alogp of the similar molecule from the source molecule.
CREATE OR REPLACE VIEW mart.v_avg_alogp_deviation AS
SELECT s.chembl_id AS source_chembl_id,
       AVG(ABS(t.alogp - s.alogp)) AS avg_alogp_deviation
FROM mart.fact_similarity f
JOIN mart.dim_molecule s ON s.molregno = f.source_molregno
JOIN mart.dim_molecule t ON t.molregno = f.target_molregno
GROUP BY s.chembl_id;

-- 4. For each (source, target): the next most similar target (row after the current one),
--    and the source's overall second most similar target.
CREATE OR REPLACE VIEW mart.v_next_most_similar AS
SELECT
    s.chembl_id AS source_chembl_id,
    t.chembl_id AS target_chembl_id,
    f.similarity,
    LEAD(t.chembl_id) OVER (
        PARTITION BY f.source_molregno ORDER BY f.similarity DESC, t.chembl_id
    ) AS next_most_similar_target,
    NTH_VALUE(t.chembl_id, 2) OVER (
        PARTITION BY f.source_molregno ORDER BY f.similarity DESC, t.chembl_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS second_most_similar_for_source
FROM mart.fact_similarity f
JOIN mart.dim_molecule s ON s.molregno = f.source_molregno
JOIN mart.dim_molecule t ON t.molregno = f.target_molregno;

-- 5. Average similarity at multiple grains via GROUPING SETS; aggregation nulls -> 'TOTAL'.
CREATE OR REPLACE VIEW mart.v_avg_similarity_grouped AS
SELECT
    COALESCE(s.chembl_id, 'TOTAL')          AS source_chembl_id,
    COALESCE(s.aromatic_rings::text, 'TOTAL') AS aromatic_rings,
    COALESCE(s.heavy_atoms::text, 'TOTAL')    AS heavy_atoms,
    AVG(f.similarity)                       AS avg_similarity
FROM mart.fact_similarity f
JOIN mart.dim_molecule s ON s.molregno = f.source_molregno
GROUP BY GROUPING SETS (
    (s.chembl_id),
    (s.aromatic_rings, s.heavy_atoms),
    (s.heavy_atoms),
    ()
);
