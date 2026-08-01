from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    s3_bucket: str
    s3_prefix: str
    aws_region: str
    dwh_dsn: str
    fingerprint_radius: int
    fingerprint_nbits: int
    similarity_scope: str
    top_n: int
    teams_webhook_url: str
    chembl_release: str
    chembl_sqlite_path: str
    migrations_path: str
    fingerprint_shard_size: int
    input_mode: str
    input_s3_prefix: str
    source_count: int
    random_seed: int

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            s3_bucket=os.environ.get("CHEMBL_S3_BUCKET", "de-school-educational-data"),
            s3_prefix=os.environ.get("CHEMBL_S3_PREFIX", "final_task/kezevadze_giorgi"),
            aws_region=os.environ.get("AWS_DEFAULT_REGION", "eu-central-1"),
            dwh_dsn=os.environ.get(
                "CHEMBL_DWH_DSN",
                "postgresql://airflow:airflow@localhost:5432/chembl_dwh",
            ),
            fingerprint_radius=int(os.environ.get("CHEMBL_FP_RADIUS", "2")),
            fingerprint_nbits=int(os.environ.get("CHEMBL_FP_NBITS", "2048")),
            similarity_scope=os.environ.get("CHEMBL_SIMILARITY_SCOPE", "sources_x_targets"),
            top_n=int(os.environ.get("CHEMBL_TOP_N", "10")),
            teams_webhook_url=os.environ.get("TEAMS_WEBHOOK_URL", ""),
            chembl_release=os.environ.get("CHEMBL_RELEASE", "35"),
            chembl_sqlite_path=os.environ.get("CHEMBL_SQLITE_PATH", "/opt/airflow/data/chembl.db"),
            migrations_path=os.environ.get("MIGRATIONS_PATH", "migrations"),
            fingerprint_shard_size=int(os.environ.get("CHEMBL_FP_SHARD_SIZE", "50000")),
            input_mode=os.environ.get("CHEMBL_INPUT_MODE", "random"),
            input_s3_prefix=os.environ.get("CHEMBL_INPUT_S3_PREFIX", "input/giorgi_kezevadze"),
            source_count=int(os.environ.get("CHEMBL_SOURCE_COUNT", "100")),
            random_seed=int(os.environ.get("CHEMBL_RANDOM_SEED", "42")),
        )


settings = Settings.from_env()
