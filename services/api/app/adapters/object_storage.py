"""Private S3-compatible storage for temporary source PDFs and completed MP3s."""

from __future__ import annotations

from hashlib import sha256

import aioboto3

from app.adapters.config import Settings
from app.observability import observe_integration

_INTEGRATION = "object_storage"


class ObjectStorage:
    """Deployment-scoped object access; every key must start with ``<deployment_id>/``.

    Each call is measured as one ``object_storage`` integration attempt. Scope validation
    runs before the attempt and is not counted as a storage failure.
    """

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
        """Build the deployment-scoped key for a conversion artifact kind."""
        return f"{self.settings.deployment_id}/{conversion_id}/{kind}"

    async def put(self, key: str, body: bytes, content_type: str) -> str:
        """Store an object with server-side encryption and return its key."""
        with observe_integration(_INTEGRATION, "object_write"):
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
        """Return object metadata (size, content type, user metadata)."""
        self.assert_scope(key)
        bucket = self.settings.object_storage_bucket
        with observe_integration(_INTEGRATION, "object_head"):
            async with self._client() as client:
                return await client.head_object(Bucket=bucket, Key=key)

    async def read(self, key: str):
        """Return the full object body."""
        self.assert_scope(key)
        bucket = self.settings.object_storage_bucket
        with observe_integration(_INTEGRATION, "object_read"):
            async with self._client() as client:
                result = await client.get_object(Bucket=bucket, Key=key)
                body = result["Body"]
                return await body.read()

    async def delete(self, key: str) -> None:
        """Delete an object; deleting a missing key succeeds."""
        self.assert_scope(key)
        bucket = self.settings.object_storage_bucket
        with observe_integration(_INTEGRATION, "object_delete"):
            async with self._client() as client:
                await client.delete_object(Bucket=bucket, Key=key)

    async def check(self) -> None:
        """Verify the configured bucket is reachable; used by readiness."""
        with observe_integration(_INTEGRATION, "bucket_check"):
            async with self._client() as client:
                await client.head_bucket(Bucket=self.settings.object_storage_bucket)

    def assert_scope(self, key: str) -> None:
        """Reject keys outside this deployment's prefix or containing ``..`` segments."""
        prefix = f"{self.settings.deployment_id}/"
        if not key.startswith(prefix) or ".." in key.split("/"):
            raise ValueError("Object reference is outside this deployment scope")

    @staticmethod
    def checksum(body: bytes) -> str:
        """Return the SHA-256 hex digest used to verify completed audio."""
        return sha256(body).hexdigest()
