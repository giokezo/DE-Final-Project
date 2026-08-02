# ChEMBL Molecular Similarity Pipeline

For a given set of input molecules, this pipeline finds the **top-10 most structurally similar
molecules** across the whole of ChEMBL, using Morgan fingerprints and Tanimoto similarity. The
results are served through a layered PostgreSQL data warehouse and a set of SQL views, and the
whole flow is orchestrated with Apache Airflow. Molecular artifacts (fingerprints, per-molecule
score tables, top-10 results) are stored on AWS S3.

## Pipeline at a glance

1. **Ingest** the four required ChEMBL tables (`chembl_id_lookup`, `molecule_dictionary`,
   `compound_properties`, `compound_structures`) into the warehouse.
2. **Compute Morgan fingerprints** (radius=2, nBits=2048) with RDKit for every molecule that has a
   structure, and store them as batched parquet shards on S3.
3. **Ingest and validate** the input molecule set (CSV batches on S3), then resolve each compound
   name to a ChEMBL molecule.
4. **Compute Tanimoto similarity** of each input molecule against all other ChEMBL molecules, save
   the full per-molecule score table to S3 as parquet, and take the **top-10** (flagging ties with
   `has_duplicates_of_last_largest_score`).
5. **Load a data mart** (`dim_molecule` + `fact_similarity`) and build the reporting **views**.

## Architecture

A thin-DAG / fat-library layout: the DAG files only wire tasks together; all logic lives in the
`chembl/` package.

```
dags/
  chembl_bootstrap_dag.py     # one-time: ingest -> core -> fingerprints
  chembl_similarity_dag.py    # recurring: inputs -> similarity -> data mart -> views
chembl/                       # ingestion, core build, fingerprints, similarity, data mart, views, S3, notifications
migrations/                   # yoyo SQL migrations (raw / core / mart / views)
infra/                        # docker-compose (Airflow + Postgres), Dockerfile, .env.example
tests/                        # unit + integration tests
```

Two DAGs keep the heavy one-time work separate from the light recurring work:

- **`chembl_bootstrap`** — `apply_migrations -> ingest_chembl_dump -> build_core_layer -> compute_fingerprints`
- **`chembl_similarity`** — `ingest_inputs -> compute_similarity -> populate_data_mart -> build_pivot_view`

### Warehouse layers

The warehouse uses three layers in a single PostgreSQL database (`chembl_dwh`):

| Layer  | Contents |
|--------|----------|
| `raw`  | The four ChEMBL source tables, loaded as-is, plus `input_compounds` (every parsed input row with a validity flag). |
| `core` | `molecule` — cleaned, typed, filtered to molecules that have a structure (the searchable universe); `input_molecule` — validated inputs resolved to ChEMBL. |
| `mart` | Star schema: `dim_molecule` + `fact_similarity`, plus the reporting views. |

### S3 layout

All results live under `s3://<bucket>/final_task/kezevadze_giorgi/`:

```
fingerprints/shard_00000.parquet ...    # Morgan fingerprints, batched
similarity/<chembl_id>.parquet          # full score table per source molecule
top10/top10.parquet                     # combined top-10 for all sources
```

## Prerequisites

- Docker and Docker Compose
- AWS credentials with access to the target S3 bucket
- The ChEMBL SQLite release dump (see *Running the pipeline*)

## Setup

```bash
cp infra/.env.example infra/.env
# edit infra/.env: set AIRFLOW_UID (run `id -u`), AWS credentials, and TEAMS_WEBHOOK_URL

make up
# equivalent to:
docker compose -f infra/docker-compose.yml up -d --build
```

The stack (defined in `infra/docker-compose.yml`) is a **Postgres 16** container plus the Airflow
webserver, scheduler, and init. On first start Postgres creates the `chembl_dwh` and
`chembl_dwh_test` databases.

- Airflow UI: http://localhost:8081  (admin / admin)
- Postgres: `localhost:5432`, database `chembl_dwh`, user `airflow`, password `airflow`

Stop the stack with `make down` (or `docker compose -f infra/docker-compose.yml down`).

Connect to the warehouse with any client, or:

```bash
docker compose -f infra/docker-compose.yml exec postgres psql -U airflow -d chembl_dwh
```

## Running the pipeline

1. **Provide the ChEMBL dump.** Download the ChEMBL SQLite release
   (`chembl_37_sqlite.tar.gz`), extract it, and place the `.db` file at `data/chembl.db`
   (mounted into the containers at `/opt/airflow/data/chembl.db`).
2. **Run the bootstrap DAG.** In the Airflow UI, unpause and trigger **`chembl_bootstrap`**. This
   ingests the dump into `raw`, builds `core.molecule`, and writes fingerprint shards to S3.
3. **Run the similarity DAG.** Trigger **`chembl_similarity`**. This reads and validates the input
   batches, resolves them to ChEMBL, computes the top-10, and loads the data mart + views.

Set `CHEMBL_INPUT_MODE=csv` to use the input CSV batches as the source molecules, or
`CHEMBL_INPUT_MODE=random` to pick a seeded random sample of `CHEMBL_SOURCE_COUNT` molecules.

## Configuration

Runtime settings come from environment variables (see `infra/.env.example`):

| Variable | Purpose |
|----------|---------|
| `CHEMBL_S3_BUCKET`, `CHEMBL_S3_PREFIX` | Output bucket and prefix |
| `CHEMBL_SQLITE_PATH` | Path to the ChEMBL dump inside the container |
| `CHEMBL_FP_RADIUS`, `CHEMBL_FP_NBITS`, `CHEMBL_FP_SHARD_SIZE` | Morgan fingerprint parameters and shard size |
| `CHEMBL_SIMILARITY_SCOPE` | `sources_x_targets` (default) or `full_n2` |
| `CHEMBL_INPUT_MODE`, `CHEMBL_INPUT_S3_PREFIX`, `CHEMBL_SOURCE_COUNT`, `CHEMBL_RANDOM_SEED` | Input source selection |
| `CHEMBL_TOP_N` | Number of top matches (default 10) |
| `TEAMS_WEBHOOK_URL` | Failure-alert webhook |

## The data mart and views

`mart.dim_molecule` — one row per molecule referenced by the fact table, with the molecule
properties: `chembl_id`, `molecule_type`, `mw_freebase`, `alogp`, `psa`, `cx_logp`,
`molecular_species`, `full_mwt`, `aromatic_rings`, `heavy_atoms`.

`mart.fact_similarity` — one row per (source, target) top-10 pair: source reference, target
reference, Tanimoto `similarity`, and `has_duplicates_of_last_largest_score`.

Five views over the mart:

| View | Description |
|------|-------------|
| `v_avg_similarity_per_source` | Average similarity per source molecule |
| `v_avg_alogp_deviation` | Average absolute deviation of the similar molecule's `alogp` from the source's |
| `v_similarity_pivot` | 10 random sources as columns, targets as rows, cells are similarity scores |
| `v_next_most_similar` | Per row: the next most similar target, and the source's second most similar target |
| `v_avg_similarity_grouped` | Average similarity at four grains (source; aromatic_rings + heavy_atoms; heavy_atoms; whole dataset) in one query with `GROUPING SETS`; aggregation nulls shown as `TOTAL` |

## Example results

Produced against ChEMBL 37 (~2.9M molecules with structures) using the input drug batches as source
molecules. The values below are reproducible from the same dump and inputs.

`mart.dim_molecule` — `cx_logp` and `molecular_species` are present but empty (see *Notes*):

```
 molregno | chembl_id  | molecule_type  | mw_freebase | alogp |  psa  | cx_logp | molecular_species | full_mwt | aromatic_rings | heavy_atoms
----------+------------+----------------+-------------+-------+-------+---------+-------------------+----------+----------------+-------------
      241 | CHEMBL8    | Small molecule |      331.35 |  1.58 | 74.57 |         |                   |   331.35 |              2 |          24
      561 | CHEMBL6730 | Small molecule |      497.42 |   6.6 | 12.47 |         |                   |   497.42 |              3 |          29
      573 | CHEMBL6437 | Small molecule |      264.37 |  3.08 |  6.48 |         |                   |   264.37 |              2 |          20
      721 | CHEMBL12   | Small molecule |      284.75 |  3.15 | 32.67 |         |                   |   284.75 |              2 |          20
      789 | CHEMBL13   | Small molecule |      267.37 |  1.61 | 50.72 |         |                   |   267.37 |              1 |          19
```

`mart.fact_similarity` — the top-10 for one source; ranks 8–10 share the last score (0.727), so
`has_duplicates_of_last_largest_score` is `t`:

```
 id  | source_molregno | target_molregno |     similarity     | has_duplicates_of_last_largest_score
-----+-----------------+-----------------+--------------------+--------------------------------------
 567 |             721 |          547289 | 0.9743589743589743 | f
 568 |             721 |           46106 |               0.85 | f
 569 |             721 |          101243 | 0.7727272727272727 | f
 570 |             721 |          185696 | 0.7727272727272727 | f
 571 |             721 |           11716 |               0.75 | f
 572 |             721 |          249069 | 0.7441860465116279 | f
 573 |             721 |         1114974 | 0.7441860465116279 | f
 574 |             721 |          249276 | 0.7272727272727273 | t
 575 |             721 |          249520 | 0.7272727272727273 | t
 576 |             721 |          291135 | 0.7272727272727273 | t
```

Top-10 most similar to IMATINIB (joined to `molecule_dictionary` for names) — the nearest match is
imatinib's own salt form, followed by close analogues:

```
 rank |    target     |    target_name    |  sim
------+---------------+-------------------+-------
    1 | CHEMBL1642    | IMATINIB MESYLATE | 0.942
    2 | CHEMBL2386595 |                   | 0.900
    3 | CHEMBL3098615 |                   | 0.886
    4 | CHEMBL3098613 |                   | 0.873
    5 | CHEMBL3098616 |                   | 0.873
    6 | CHEMBL3098614 |                   | 0.871
    7 | CHEMBL4777959 |                   | 0.870
    8 | CHEMBL4797115 |                   | 0.870
    9 | CHEMBL4748697 |                   | 0.868
   10 | CHEMBL2386591 |                   | 0.859
```

`mart.v_avg_similarity_per_source`:

```
 source_chembl_id |   avg_similarity
------------------+--------------------
 CHEMBL1168       | 0.9711038961038962
 CHEMBL1200699    | 0.9647542103311672
 CHEMBL809        |   0.96203007518797
 CHEMBL529        | 0.9503187098286359
 CHEMBL502        | 0.9249701597810841
 CHEMBL83         | 0.9214743589743591
 CHEMBL1064       | 0.9144998578269664
 CHEMBL1771       |  0.895291699534613
 CHEMBL521        | 0.8932583823295724
 CHEMBL1508       | 0.8903378304085852
```

`mart.v_avg_alogp_deviation`:

```
 source_chembl_id | avg_alogp_deviation
------------------+---------------------
 CHEMBL1059       | 0.22899999999999993
 CHEMBL1064       | 0.47000000000000003
 CHEMBL1082       |              0.1875
 CHEMBL1112       | 0.29300000000000004
 CHEMBL113        |               0.628
 CHEMBL1168       |  0.2730000000000001
 CHEMBL1175       | 0.32899999999999985
 CHEMBL118        |               0.717
```

`mart.v_next_most_similar` (source `CHEMBL8`):

```
 source_chembl_id | target_chembl_id | similarity | next_most_similar_target | second_most_similar_for_source
------------------+------------------+------------+--------------------------+--------------------------------
 CHEMBL8          | CHEMBL1202       |      0.979 | CHEMBL4303345            | CHEMBL4303345
 CHEMBL8          | CHEMBL4303345    |      0.958 | CHEMBL35974              | CHEMBL4303345
 CHEMBL8          | CHEMBL35974      |      0.920 | CHEMBL15361              | CHEMBL4303345
 CHEMBL8          | CHEMBL15361      |      0.918 | CHEMBL1077975            | CHEMBL4303345
 CHEMBL8          | CHEMBL1077975    |      0.868 | CHEMBL109111             | CHEMBL4303345
 CHEMBL8          | CHEMBL109111     |      0.865 | CHEMBL151265             | CHEMBL4303345
 CHEMBL8          | CHEMBL151265     |      0.860 | CHEMBL71417              | CHEMBL4303345
 CHEMBL8          | CHEMBL71417      |      0.824 | CHEMBL142514             | CHEMBL4303345
 CHEMBL8          | CHEMBL142514     |      0.816 | CHEMBL334726             | CHEMBL4303345
 CHEMBL8          | CHEMBL334726     |      0.816 |                          | CHEMBL4303345
```

`mart.v_avg_similarity_grouped` — the four grains in one query (`GROUPING SETS`, no `UNION`);
aggregation nulls are shown as `TOTAL`:

```
 source_chembl_id | aromatic_rings | heavy_atoms | avg_similarity
------------------+----------------+-------------+----------------
 CHEMBL1059       | TOTAL          | TOTAL       |          0.726
 CHEMBL1064       | TOTAL          | TOTAL       |          0.914
 TOTAL            | 2              | 29          |          0.866
 TOTAL            | 1              | 28          |          0.834
 TOTAL            | TOTAL          | 29          |          0.838
 TOTAL            | TOTAL          | 41          |          0.866
 TOTAL            | TOTAL          | TOTAL       |          0.815
```

`mart.v_similarity_pivot` — targets as rows, the 10 (randomly chosen) source molecules as columns,
each cell the similarity where the target is in that source's top-10. The grid is sparse; four of
the ten source columns are shown:

```
 target_chembl_id |      CHEMBL83      |     CHEMBL553      | CHEMBL654 |     CHEMBL1082
------------------+--------------------+--------------------+-----------+--------------------
 CHEMBL10147      | 0.8974358974358975 |                    |           |
 CHEMBL1078033    |                    |                    |           | 0.8235294117647058
 CHEMBL1079742    |                    | 0.9791666666666666 |           |
 CHEMBL111184     |                    |                    |      0.56 |
 CHEMBL113238     |                    |                    |      0.56 |
 CHEMBL1206124    |                    |                    |           | 0.7014925373134329
```

## Notes and design decisions

**Similarity scope.** A full all-vs-all matrix over ChEMBL is ~2.9M × 2.9M ≈ 8.4 trillion
comparisons and several terabytes of output — impractical on a single machine. The pipeline instead
computes each **input** molecule against **all** ChEMBL molecules (roughly `sources × 2.9M`), which
is what the top-10 requirement needs and completes in minutes. The behaviour is controlled by
`CHEMBL_SIMILARITY_SCOPE`. Fingerprints, however, are computed and stored for the **full** molecule
set, so any molecule can be used as a query later.

Benchmark (single machine, ChEMBL 37): the bootstrap DAG (ingest + core + all fingerprints)
completes in roughly 15 minutes; the similarity DAG (input resolution, similarity, mart, views)
in under 10 minutes.

**`cx_logp` and `molecular_species`.** These ChemAxon-derived properties were removed from ChEMBL
in recent releases (licensing) and do not exist in ChEMBL 37. The dimension table keeps both columns
as required, populated with `NULL`; the ingestion tolerates columns that are absent from the dump.

**ChEMBL release.** ChEMBL 37 (the current release) is used. The `raw` schema loads the columns
required downstream; missing columns are stored as `NULL`.

## Failure notifications

Both DAGs attach an `on_failure_callback` that posts an MS Teams Adaptive Card (via a Power Automate
webhook, `TEAMS_WEBHOOK_URL`) whenever a task fails — with the DAG, task, time, and a link to the
task log. With no webhook configured, failures are logged instead.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

make lint           # ruff
make typecheck      # mypy
pytest tests --ignore=tests/integration   # unit tests
make test           # full suite (integration tests run against a dedicated test database)
```

Migrations are managed with `yoyo`; each layer has a matching rollback script. The code targets
PEP 8, and is checked with `ruff` and `mypy`.
