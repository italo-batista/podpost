import asyncio
import hashlib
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


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["openai-compatible", "deepgram"])
async def test_configured_provider_completes_conversion_with_existing_artifact_contract(
    monkeypatch, provider
):
    config = settings(
        speech_provider=provider,
        speech_model="aura-2-thalia-en" if provider == "deepgram" else "voice-model",
        speech_endpoint=(
            "https://api.deepgram.com/v1"
            if provider == "deepgram"
            else "https://provider.example/v1"
        ),
    )
    expected_url = (
        "https://api.deepgram.com/v1/speak?model=aura-2-thalia-en"
        if provider == "deepgram"
        else "https://provider.example/v1/audio/speech"
    )
    expected_auth = (
        "Token provider-key" if provider == "deepgram" else "Bearer provider-key"
    )
    audio = b"ID3" + provider.encode()
    requests = []

    async def handler(request):
        requests.append(request)
        assert str(request.url) == expected_url
        assert request.headers["authorization"] == expected_auth
        if provider == "deepgram":
            assert request.content == b'{"text":"hello"}'
        else:
            assert b'"input":"hello"' in request.content
        return httpx.Response(200, headers={"content-type": "audio/mpeg"}, content=audio)

    original_async_client = httpx.AsyncClient

    def mock_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return original_async_client(*args, **kwargs)

    monkeypatch.setattr(convert.httpx, "AsyncClient", mock_client)
    reports = []
    uploaded = AsyncMock()
    monkeypatch.setattr(convert, "_download_source", AsyncMock(return_value=b"pdf"))
    monkeypatch.setattr(convert, "extract_text_chunks", lambda *_args, **_kwargs: ["hello"])
    monkeypatch.setattr(
        convert, "_report", AsyncMock(side_effect=lambda *args: reports.append(args))
    )
    monkeypatch.setattr(convert, "_upload_audio", uploaded)

    await convert.convert_job(config, job_for(config))

    assert len(requests) == 1
    uploaded.assert_awaited_once()
    assert uploaded.await_args.args[2] == audio
    assert reports[-1][2] == "complete"
    assert reports[-1][3] == {
        "object_ref": f"{config.deployment_id}/{'c' * 43}/podpost_audio",
        "media_type": "audio/mpeg",
        "size_bytes": len(audio),
        "checksum": hashlib.sha256(audio).hexdigest(),
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("provider", "status_code", "failure_code"),
    [
        ("openai-compatible", 401, "provider_rejected_request"),
        ("deepgram", 401, "provider_rejected_request"),
        ("openai-compatible", 503, "provider_unavailable"),
        ("deepgram", 503, "provider_unavailable"),
    ],
)
async def test_provider_http_errors_map_to_safe_codes_without_partial_audio(
    monkeypatch, caplog, provider, status_code, failure_code
):
    config = settings(
        speech_provider=provider,
        speech_model="aura-2-thalia-en" if provider == "deepgram" else "voice-model",
        speech_endpoint=(
            "https://api.deepgram.com/v1"
            if provider == "deepgram"
            else "https://provider.example/v1"
        ),
        max_attempts=1,
    )

    async def handler(_request):
        return httpx.Response(status_code, text="provider-secret internal details")

    original_async_client = httpx.AsyncClient

    def mock_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return original_async_client(*args, **kwargs)

    monkeypatch.setattr(convert.httpx, "AsyncClient", mock_client)
    reports = []
    uploaded = AsyncMock()
    monkeypatch.setattr(convert, "_download_source", AsyncMock(return_value=b"pdf"))
    monkeypatch.setattr(convert, "extract_text_chunks", lambda *_args, **_kwargs: ["hello"])
    monkeypatch.setattr(
        convert, "_report", AsyncMock(side_effect=lambda *args: reports.append(args))
    )
    monkeypatch.setattr(convert, "_upload_audio", uploaded)
    monkeypatch.setattr(convert, "_delete_object", AsyncMock())

    await convert.convert_job(config, job_for(config))

    assert reports[-1][2:] == ("fail", {"code": failure_code})
    uploaded.assert_not_awaited()
    assert "provider-secret" not in caplog.text
    assert "internal details" not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["openai-compatible", "deepgram"])
async def test_provider_timeout_maps_to_safe_code(monkeypatch, provider):
    config = settings(
        speech_provider=provider,
        speech_model="aura-2-thalia-en" if provider == "deepgram" else "voice-model",
        speech_endpoint=(
            "https://api.deepgram.com/v1"
            if provider == "deepgram"
            else "https://provider.example/v1"
        ),
        max_attempts=1,
    )

    async def handler(_request):
        raise httpx.ReadTimeout("provider-secret")

    original_async_client = httpx.AsyncClient

    def mock_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return original_async_client(*args, **kwargs)

    monkeypatch.setattr(convert.httpx, "AsyncClient", mock_client)
    reports = []
    monkeypatch.setattr(convert, "_download_source", AsyncMock(return_value=b"pdf"))
    monkeypatch.setattr(convert, "extract_text_chunks", lambda *_args, **_kwargs: ["hello"])
    monkeypatch.setattr(
        convert, "_report", AsyncMock(side_effect=lambda *args: reports.append(args))
    )
    monkeypatch.setattr(convert, "_delete_object", AsyncMock())

    await convert.convert_job(config, job_for(config))

    assert reports[-1][2:] == ("fail", {"code": "processing_timeout"})


@pytest.mark.asyncio
async def test_deepgram_invalid_media_type_maps_to_safe_failure_without_upload(monkeypatch):
    config = settings(
        speech_provider="deepgram",
        speech_model="aura-2-thalia-en",
        speech_endpoint="https://api.deepgram.com/v1",
        max_attempts=1,
    )

    async def handler(_request):
        return httpx.Response(
            200, headers={"content-type": "application/json"}, content=b'{"error":"secret"}'
        )

    original_async_client = httpx.AsyncClient

    def mock_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return original_async_client(*args, **kwargs)

    monkeypatch.setattr(convert.httpx, "AsyncClient", mock_client)
    reports = []
    uploaded = AsyncMock()
    monkeypatch.setattr(convert, "_download_source", AsyncMock(return_value=b"pdf"))
    monkeypatch.setattr(convert, "extract_text_chunks", lambda *_args, **_kwargs: ["hello"])
    monkeypatch.setattr(
        convert, "_report", AsyncMock(side_effect=lambda *args: reports.append(args))
    )
    monkeypatch.setattr(convert, "_upload_audio", uploaded)
    monkeypatch.setattr(convert, "_delete_object", AsyncMock())

    await convert.convert_job(config, job_for(config))

    assert reports[-1][2:] == ("fail", {"code": "synthesis_failed"})
    uploaded.assert_not_awaited()
