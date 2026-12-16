"""Worker access to the private S3-compatible object store.

Every call is measured as one ``object_storage`` integration attempt. Keys are built by the
caller from the validated, deployment-scoped job and are never used as metric labels.
"""

from __future__ import annotations

import hashlib

import aioboto3

from app.config import WorkerSettings
from app.observability import observe_integration

_INTEGRATION = "object_storage"


def _client(settings: WorkerSettings):
    return aioboto3.Session().client(
        "s3",
        endpoint_url=settings.object_storage_endpoint,
        region_name=settings.object_storage_region,
        aws_access_key_id=settings.object_storage_access_key,
        aws_secret_access_key=settings.object_storage_secret_key,
    )


async def download_object(settings: WorkerSettings, key: str) -> bytes:
    """Return the body of a stored object (the uploaded source PDF)."""
    with observe_integration(_INTEGRATION, "object_read"):
        async with _client(settings) as client:
            result = await client.get_object(Bucket=settings.object_storage_bucket, Key=key)
            return await result["Body"].read()


async def upload_audio(settings: WorkerSettings, key: str, audio: bytes) -> None:
    """Store completed MP3 audio, encrypted, with the SHA-256 the API later verifies."""
    with observe_integration(_INTEGRATION, "object_write"):
        async with _client(settings) as client:
            await client.put_object(
                Bucket=settings.object_storage_bucket,
                Key=key,
                Body=audio,
                ContentType="audio/mpeg",
                ServerSideEncryption="AES256",
                Metadata={"sha256": hashlib.sha256(audio).hexdigest()},
            )


async def delete_object(settings: WorkerSettings, key: str) -> None:
    """Delete an object; deleting a missing key succeeds."""
    with observe_integration(_INTEGRATION, "object_delete"):
        async with _client(settings) as client:
            await client.delete_object(Bucket=settings.object_storage_bucket, Key=key)
