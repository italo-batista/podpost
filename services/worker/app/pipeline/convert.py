from __future__ import annotations

import asyncio
import hashlib
import logging

import aioboto3
import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.config import WorkerSettings
from app.pipeline.pdf_validation import PdfCompatibilityError, extract_text_chunks
from app.providers.speech_provider import synthesize_speech
from app.providers.text_provider import prepare_text

logger = logging.getLogger(__name__)


class ConversionJob(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(ge=1, le=1)
    conversion_id: str = Field(min_length=32, max_length=128)
    deployment_id: str = Field(pattern="^[a-z0-9][a-z0-9-]{0,62}$")
    source_object_ref: str = Field(min_length=1, max_length=512)
    config_version: str = Field(min_length=1, max_length=128)
    attempt: int = Field(ge=1, le=3)
    trace_id: str | None = Field(default=None, max_length=128)


class ConversionFailure(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _validate_job(job: dict, settings: WorkerSettings) -> None:
    try:
        validated = ConversionJob.model_validate(job)
    except ValidationError:
        raise ConversionFailure("processing_timeout") from None
    if (
        validated.schema_version != 1
        or validated.deployment_id != settings.deployment_id
        or validated.config_version != settings.config_version()
        or validated.attempt not in range(1, settings.max_attempts + 1)
    ):
        raise ConversionFailure("processing_timeout")
    if not validated.source_object_ref.startswith(
        f"{settings.deployment_id}/{validated.conversion_id}/"
    ):
        raise ConversionFailure("processing_timeout")


async def _report(settings: WorkerSettings, conversion_id: str, action: str, body: dict) -> None:
    async with httpx.AsyncClient(
        base_url=settings.internal_api_url.rstrip("/"),
        headers={"Authorization": f"Bearer {settings.worker_token}"},
        timeout=httpx.Timeout(10.0),
    ) as client:
        response = await client.post(
            f"/internal/v1/conversions/{conversion_id}/{action}", json=body
        )
        response.raise_for_status()


async def _download_source(settings: WorkerSettings, key: str) -> bytes:
    session = aioboto3.Session()
    async with session.client(
        "s3",
        endpoint_url=settings.object_storage_endpoint,
        region_name=settings.object_storage_region,
        aws_access_key_id=settings.object_storage_access_key,
        aws_secret_access_key=settings.object_storage_secret_key,
    ) as client:
        result = await client.get_object(Bucket=settings.object_storage_bucket, Key=key)
        return await result["Body"].read()


async def _upload_audio(settings: WorkerSettings, key: str, audio: bytes) -> None:
    session = aioboto3.Session()
    async with session.client(
        "s3",
        endpoint_url=settings.object_storage_endpoint,
        region_name=settings.object_storage_region,
        aws_access_key_id=settings.object_storage_access_key,
        aws_secret_access_key=settings.object_storage_secret_key,
    ) as client:
        await client.put_object(
            Bucket=settings.object_storage_bucket,
            Key=key,
            Body=audio,
            ContentType="audio/mpeg",
            ServerSideEncryption="AES256",
            Metadata={"sha256": hashlib.sha256(audio).hexdigest()},
        )


async def _delete_object(settings: WorkerSettings, key: str) -> None:
    session = aioboto3.Session()
    async with session.client(
        "s3",
        endpoint_url=settings.object_storage_endpoint,
        region_name=settings.object_storage_region,
        aws_access_key_id=settings.object_storage_access_key,
        aws_secret_access_key=settings.object_storage_secret_key,
    ) as client:
        await client.delete_object(Bucket=settings.object_storage_bucket, Key=key)


async def convert_job(settings: WorkerSettings, job: dict) -> None:
    _validate_job(job, settings)
    conversion_id = job["conversion_id"]
    audio_key = f"{settings.deployment_id}/{conversion_id}/podpost_audio"

    try:
        source = await _download_source(settings, job["source_object_ref"])
        chunks = extract_text_chunks(source, max_pages=settings.max_pdf_pages)
        await _report(
            settings,
            conversion_id,
            "progress",
            {"stage": "preparing_audio", "progress_percent": 0},
        )
        audio_parts: list[bytes] = []
        timeout = httpx.Timeout(120.0, connect=10.0)
        async with httpx.AsyncClient(timeout=timeout) as provider:
            for index, chunk in enumerate(chunks):
                audio_parts.append(await _synthesize_chunk(provider, settings, chunk))
                percent = round((index + 1) * 100 / len(chunks))
                await _report(
                    settings,
                    conversion_id,
                    "progress",
                    {"stage": "synthesizing_audio", "progress_percent": percent},
                )
        audio = b"".join(audio_parts)
        if not audio:
            raise ConversionFailure("synthesis_failed")
        await _upload_audio(settings, audio_key, audio)
        await _report(
            settings,
            conversion_id,
            "complete",
            {
                "object_ref": audio_key,
                "media_type": "audio/mpeg",
                "size_bytes": len(audio),
                "checksum": hashlib.sha256(audio).hexdigest(),
            },
        )
    except PdfCompatibilityError as error:
        await _report(settings, conversion_id, "fail", {"code": error.code})
    except (httpx.TimeoutException, TimeoutError):
        await _delete_if_present(settings, audio_key)
        await _report(settings, conversion_id, "fail", {"code": "processing_timeout"})
    except httpx.HTTPStatusError as error:
        await _delete_if_present(settings, audio_key)
        code = (
            "provider_unavailable"
            if error.response.status_code >= 500
            else "provider_rejected_request"
        )
        await _report(settings, conversion_id, "fail", {"code": code})
    except httpx.HTTPError:
        await _delete_if_present(settings, audio_key)
        await _report(settings, conversion_id, "fail", {"code": "provider_unavailable"})
    except ConversionFailure as error:
        await _delete_if_present(settings, audio_key)
        await _report(settings, conversion_id, "fail", {"code": error.code})
    except Exception:
        await _delete_if_present(settings, audio_key)
        logger.warning("Conversion failed due to an internal processing error")
        await _report(settings, conversion_id, "fail", {"code": "synthesis_failed"})


async def _delete_if_present(settings: WorkerSettings, key: str) -> None:
    try:
        await _delete_object(settings, key)
    except Exception:
        logger.warning("Unable to remove temporary audio object")


async def _synthesize_chunk(
    client: httpx.AsyncClient, settings: WorkerSettings, text: str
) -> bytes:
    for attempt in range(settings.max_attempts):
        try:
            prepared = await prepare_text(client, settings, text)
            return await synthesize_speech(client, settings, prepared)
        except httpx.HTTPStatusError as error:
            if error.response.status_code < 500 or attempt + 1 == settings.max_attempts:
                raise
        except (httpx.TimeoutException, httpx.TransportError):
            if attempt + 1 == settings.max_attempts:
                raise
        await asyncio.sleep(min(2**attempt, 4))
    raise ConversionFailure("synthesis_failed")
