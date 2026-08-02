import boto3
from moto import mock_aws

from chembl.storage import S3Storage


@mock_aws
def test_put_get_list_roundtrip():
    boto3.client("s3", region_name="eu-central-1").create_bucket(
        Bucket="test-bucket",
        CreateBucketConfiguration={"LocationConstraint": "eu-central-1"},
    )
    store = S3Storage(bucket="test-bucket", prefix="final_task/kezevadze_giorgi")

    key = store.key("fingerprints", "shard_00000.parquet")
    store.put_bytes(key, b"payload")

    assert key == "final_task/kezevadze_giorgi/fingerprints/shard_00000.parquet"
    assert store.get_bytes(key) == b"payload"
    assert key in store.list_keys("final_task/kezevadze_giorgi/")
