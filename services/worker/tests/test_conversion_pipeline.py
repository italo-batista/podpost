import asyncio
from unittest.mock import AsyncMock

import httpx
import pytest

from app.config import WorkerSettings
from app.pipeline import convert
from app.pipeline.pdf_validation import PdfCompatibilityError


def settings(**overrides) -> WorkerSettings:
    values = {
        "deployment_id": "podpost-test",
        "internal_api_url": "http://podpost-api:8000",
        "object_storage_endpoint": "http://minio:9000",
        "object_storage_bucket": "podpost",
        "object_storage_access_key": "access",
        "object_storage_secret_key": "secret",
        "speech_provider": "openai-compatible",
        "speech_model": "voice-model",
        "speech_endpoint": "https://provider.example/v1",
        "speech_provider_api_key": "provider-key",
        "max_attempts": 2,
    }
    values.update(overrides)
    return WorkerSettings(**values)


def job_for(config: WorkerSettings) -> dict:
    return {
        "schema_version": 1,
        "conversion_id": "c" * 43,
        "deployment_id": config.deployment_id,
        "source_object_ref": f"{config.deployment_id}/{'c' * 43}/source_pdf",
        "config_version": config.config_version(),
        "attempt": 1,
    }


@pytest.mark.asyncio
async def test_worker_publishes_only_fully_synthesized_audio(monkeypatch):
    config = settings()
    reports = []
    monkeypatch.setattr(convert, "_download_source", AsyncMock(return_value=b"pdf"))
    monkeypatch.setattr(convert, "extract_text_chunks", lambda *_args, **_kwargs: ["one", "two"])
    monkeypatch.setattr(
        convert, "_report", AsyncMock(side_effect=lambda *args: reports.append(args))
    )
    monkeypatch.setattr(convert, "_synthesize_chunk", AsyncMock(side_effect=[b"mp3-a", b"mp3-b"]))
    upload = AsyncMock()
    monkeypatch.setattr(convert, "_upload_audio", upload)

    await convert.convert_job(config, job_for(config))

    assert upload.await_args.args[2] == b"mp3-amp3-b"
    assert reports[-1][2] == "complete"
    assert [entry[3]["progress_percent"] for entry in reports if entry[2] == "progress"] == [
        0,
        50,
        100,
    ]


@pytest.mark.asyncio
async def test_worker_reports_safe_pdf_failure_without_publishing_audio(monkeypatch):
    config = settings()
    reports = []
    monkeypatch.setattr(convert, "_download_source", AsyncMock(return_value=b"pdf"))
    monkeypatch.setattr(
        convert,
        "extract_text_chunks",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            PdfCompatibilityError("no_extractable_text", "No text")
        ),
    )
    monkeypatch.setattr(
        convert, "_report", AsyncMock(side_effect=lambda *args: reports.append(args))
    )
    upload = AsyncMock()
    monkeypatch.setattr(convert, "_upload_audio", upload)

    await convert.convert_job(config, job_for(config))

    assert reports[-1][2:] == ("fail", {"code": "no_extractable_text"})
    upload.assert_not_awaited()


@pytest.mark.asyncio
async def test_provider_retries_are_bounded(monkeypatch):
    config = settings(max_attempts=2)
    prepare = AsyncMock(side_effect=[httpx.ConnectError("network"), "narration"])
    synthesize = AsyncMock(return_value=b"mp3")
    sleep = AsyncMock()
    monkeypatch.setattr(convert, "prepare_text", prepare)
    monkeypatch.setattr(convert, "synthesize_speech", synthesize)
    monkeypatch.setattr(asyncio, "sleep", sleep)

    result = await convert._synthesize_chunk(object(), config, "source")

    assert result == b"mp3"
    assert prepare.await_count == 2
    assert synthesize.await_count == 1
    sleep.assert_awaited_once()
