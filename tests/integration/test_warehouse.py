import io
import sqlite3

import boto3
import pyarrow as pa
import pyarrow.parquet as pq
from moto import mock_aws

from chembl import db
from chembl.core import build_core
from chembl.datamart import build_datamart
from chembl.ingestion import ingest_dump
from chembl.storage import S3Storage
from chembl.views import build_pivot_view


def _mini_dump(path: str) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE chembl_id_lookup(chembl_id TEXT, entity_type TEXT, entity_id INT, status TEXT);
        INSERT INTO chembl_id_lookup VALUES
            ('CHEMBL1','COMPOUND',1,'a'),('CHEMBL2','COMPOUND',2,'a'),('CHEMBL3','COMPOUND',3,'a');
        CREATE TABLE molecule_dictionary(molregno INT, chembl_id TEXT, pref_name TEXT,
            molecule_type TEXT);
        INSERT INTO molecule_dictionary VALUES
            (1,'CHEMBL1','A','Small molecule'),(2,'CHEMBL2','B','Small molecule'),
            (3,'CHEMBL3','NoStruct','Small molecule');
        CREATE TABLE compound_properties(molregno INT, mw_freebase REAL, alogp REAL, psa REAL,
            cx_logp REAL, molecular_species TEXT, full_mwt REAL, aromatic_rings INT,
            heavy_atoms INT);
        INSERT INTO compound_properties VALUES
            (1,180,1.3,63,1.2,'NEUTRAL',180,1,13),(2,78,2.1,0,2.0,'NEUTRAL',78,1,6);
        CREATE TABLE compound_structures(molregno INT, canonical_smiles TEXT,
            standard_inchi_key TEXT);
        INSERT INTO compound_structures VALUES
            (1,'CC(=O)Oc1ccccc1C(=O)O','K1'),(2,'c1ccccc1','K2'),(3,NULL,'K3');
        """
    )
    conn.commit()
    conn.close()


def test_ingest_then_core_keeps_only_molecules_with_structures(clean_dwh, tmp_path):
    path = str(tmp_path / "mini.db")
    _mini_dump(path)

    ingest_dump(path, clean_dwh)
    inserted = build_core(clean_dwh)

    assert inserted == 2  # molregno 3 (NULL smiles) dropped
    with db.connection(clean_dwh) as conn, conn.cursor() as cursor:
        cursor.execute("SELECT chembl_id FROM core.molecule ORDER BY molregno")
        assert [row[0] for row in cursor.fetchall()] == ["CHEMBL1", "CHEMBL2"]


def _top10_bytes() -> bytes:
    rows = [
        (1, "CHEMBL1", 2, "CHEMBL2", 0.5, False),
        (1, "CHEMBL1", 3, "CHEMBL3", 0.3, False),
        (2, "CHEMBL2", 1, "CHEMBL1", 0.5, False),
        (3, "CHEMBL3", 1, "CHEMBL1", 0.4, False),
    ]
    table = pa.table(
        {
            "source_molregno": pa.array([r[0] for r in rows], pa.int64()),
            "source_chembl_id": pa.array([r[1] for r in rows]),
            "target_molregno": pa.array([r[2] for r in rows], pa.int64()),
            "target_chembl_id": pa.array([r[3] for r in rows]),
            "similarity": pa.array([r[4] for r in rows], pa.float64()),
            "has_duplicates_of_last_largest_score": pa.array([r[5] for r in rows], pa.bool_()),
        }
    )
    buffer = io.BytesIO()
    pq.write_table(table, buffer)
    return buffer.getvalue()


@mock_aws
def test_datamart_and_views_end_to_end(clean_dwh):
    with db.connection(clean_dwh) as conn, conn.cursor() as cursor:
        cursor.execute(
            "INSERT INTO raw.molecule_dictionary (molregno, chembl_id, pref_name, molecule_type) "
            "VALUES (1,'CHEMBL1','A','Small molecule'),(2,'CHEMBL2','B','Small molecule'),"
            "(3,'CHEMBL3','C','Small molecule')"
        )
        cursor.execute(
            "INSERT INTO raw.compound_properties (molregno, alogp, aromatic_rings, heavy_atoms) "
            "VALUES (1,1.0,1,10),(2,2.0,1,10),(3,3.0,2,20)"
        )

    boto3.client("s3", region_name="eu-central-1").create_bucket(
        Bucket="test-bucket", CreateBucketConfiguration={"LocationConstraint": "eu-central-1"}
    )
    store = S3Storage(bucket="test-bucket", prefix="final_task/kezevadze_giorgi")
    store.put_bytes(store.key("top10", "top10.parquet"), _top10_bytes())

    result = build_datamart(clean_dwh, store)
    assert result == {"dim_molecules": 3, "fact_rows": 4, "referenced": 3}

    build_pivot_view(clean_dwh, sources=["CHEMBL1", "CHEMBL2"])
    with db.connection(clean_dwh) as conn, conn.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM mart.v_avg_similarity_per_source")
        assert cursor.fetchone()[0] == 3
        cursor.execute(
            "SELECT count(*) FROM mart.v_avg_similarity_grouped WHERE source_chembl_id = 'TOTAL'"
        )
        assert cursor.fetchone()[0] >= 1
        cursor.execute("SELECT count(*) FROM mart.v_similarity_pivot")
        assert cursor.fetchone()[0] == 3
