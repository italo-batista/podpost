from __future__ import annotations

from hashlib import sha256

import aioboto3

from app.adapters.config import Settings


class ObjectStorage:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.session = aioboto3.Session()

    def _client(self):
        return self.session.client(
            "s3",
            endpoint_url=self.settings.object_storage_endpoint,
            region_name=self.settings.object_storage_region,
            aws_access_key_id=self.settings.object_storage_access_key,
            aws_secret_access_key=self.settings.object_storage_secret_key,
        )

    def object_key(self, conversion_id: str, kind: str) -> str:
        return f"{self.settings.deployment_id}/{conversion_id}/{kind}"

    async def put(self, key: str, body: bytes, content_type: str) -> str:
        async with self._client() as client:
            await client.put_object(
                Bucket=self.settings.object_storage_bucket,
                Key=key,
                Body=body,
                ContentType=content_type,
                ServerSideEncryption="AES256",
            )
        return key

    async def head(self, key: str) -> dict:
        self.assert_scope(key)
        async with self._client() as client:
            return await client.head_object(Bucket=self.settings.object_storage_bucket, Key=key)

    async def read(self, key: str):
        self.assert_scope(key)
        async with self._client() as client:
            result = await client.get_object(Bucket=self.settings.object_storage_bucket, Key=key)
            body = result["Body"]
            return await body.read()

    async def delete(self, key: str) -> None:
        self.assert_scope(key)
        async with self._client() as client:
            await client.delete_object(Bucket=self.settings.object_storage_bucket, Key=key)

    def assert_scope(self, key: str) -> None:
        prefix = f"{self.settings.deployment_id}/"
        if not key.startswith(prefix) or ".." in key.split("/"):
            raise ValueError("Object reference is outside this deployment scope")

    @staticmethod
    def checksum(body: bytes) -> str:
        return sha256(body).hexdigest()
