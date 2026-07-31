from __future__ import annotations

from typing import Any

from chembl.config import settings


class S3Storage:
    def __init__(
        self,
        bucket: str | None = None,
        prefix: str | None = None,
        client: Any = None,
    ) -> None:
        self.bucket = bucket or settings.s3_bucket
        self.prefix = (prefix if prefix is not None else settings.s3_prefix).rstrip("/")
        self._client = client

    @property
    def client(self) -> Any:
        if self._client is None:
            import boto3

            self._client = boto3.client("s3", region_name=settings.aws_region)
        return self._client

    def key(self, *parts: str) -> str:
        return "/".join([self.prefix, *parts])

    def put_bytes(self, key: str, data: bytes) -> None:
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data)

    def get_bytes(self, key: str) -> bytes:
        response = self.client.get_object(Bucket=self.bucket, Key=key)
        return response["Body"].read()

    def list_keys(self, prefix: str) -> list[str]:
        paginator = self.client.get_paginator("list_objects_v2")
        keys: list[str] = []
        for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
            keys.extend(obj["Key"] for obj in page.get("Contents", []))
        return keys
