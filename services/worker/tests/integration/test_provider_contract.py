"""Provider contract tests: real adapters and pipeline, HTTPX-intercepted responses.

Each supported speech provider is exercised for success, authentication failure, rate
limiting, timeout, malformed response, and server error. Assertions cover the request
contract, the safe failure code reported to the API, and per-attempt metric deltas
(retried 5xx/timeouts produce one sample per attempt).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from unittest.mock import AsyncMock

import httpx
import pytest

from app.pipeline import convert
from tests.integration.conftest import fixture_json, sample, worker_settings

pytestmark = pytest.mark.integration

AUDIO = b"ID3" + b"\x00" * 32
CONVERSION_ID = "c" * 43


def job_for(settings) -> dict:
    return {
        "schema_version": 1,
        "conversion_id": CONVERSION_ID,
        "deployment_id": settings.deployment_id,
        "source_object_ref": f"{settings.deployment_id}/{CONVERSION_ID}/source_pdf",
        "config_version": settings.config_version(),
        "attempt": 1,
    }


def speech_attempts(provider, outcome, status_class="none"):
    return sample(
        "podpost_integration_requests_total",
        service="worker",
        integration="speech_provider",
        provider=provider,
        operation="speech_synthesis",
        outcome=outcome,
        status_class=status_class,
    )


def speech_failures(provider, error_type, status_class="none"):
    return sample(
        "podpost_integration_failures_total",
        service="worker",
        integration="speech_provider",
        provider=provider,
        operation="speech_synthesis",
        error_type=error_type,
        status_class=status_class,
    )


def speech_durations(provider, outcome):
    return sample(
        "podpost_integration_request_duration_seconds_count",
        service="worker",
        integration="speech_provider",
        provider=provider,
        operation="speech_synthesis",
        outcome=outcome,
    )


def success_response(provider: str) -> httpx.Response:
    return httpx.Response(200, headers={"content-type": "audio/mpeg"}, content=AUDIO)


def error_response(provider: str, status: int) -> httpx.Response:
    body = fixture_json("deepgram_error.json" if provider == "deepgram" else "openai_error.json")
    return httpx.Response(status, json=body)


def malformed_response(provider: str) -> httpx.Response:
    if provider == "deepgram":
        return httpx.Response(200, headers={"content-type": "application/json"}, json={})
    return httpx.Response(200, headers={"content-type": "audio/mpeg"}, content=b"")


def expected_request(provider: str, request: httpx.Request) -> None:
    settings = worker_settings(provider)
    if provider == "deepgram":
        assert request.url.path == "/v1/speak"
        assert request.url.params["model"] == settings.speech_model
        assert request.headers["authorization"] == "Token fixture-key-not-a-credential"
        assert json.loads(request.content) == {"text": "fixture chunk"}
    else:
        assert request.url.path == "/v1/audio/speech"
        assert request.headers["authorization"] == "Bearer fixture-key-not-a-credential"
        body = json.loads(request.content)
        assert body["input"] == "fixture chunk"
        assert body["response_format"] == "mp3"


@pytest.fixture
def pipeline(monkeypatch):
    """Patch storage and API callbacks; return a runner that intercepts provider HTTP."""
    reports: list[tuple] = []
    uploads: list[bytes] = []
    monkeypatch.setattr(convert, "_download_source", AsyncMock(return_value=b"%PDF-"))
    monkeypatch.setattr(convert, "extract_text_chunks", lambda *_a, **_k: ["fixture chunk"])
    monkeypatch.setattr(convert, "_delete_object", AsyncMock())
    monkeypatch.setattr(
        convert, "_upload_audio", AsyncMock(side_effect=lambda _s, _k, audio: uploads.append(audio))
    )
    monkeypatch.setattr(
        convert, "_report", AsyncMock(side_effect=lambda *args: reports.append(args[2:]))
    )
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    original = httpx.AsyncClient

    async def run(settings, handler):
        def client(*args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(handler)
            return original(*args, **kwargs)

        monkeypatch.setattr(convert.httpx, "AsyncClient", client)
        await convert.convert_job(settings, job_for(settings))
        return reports, uploads

    return run


PROVIDERS = ["openai-compatible", "deepgram"]


@pytest.mark.parametrize("provider", PROVIDERS)
async def test_success_publishes_audio_and_records_one_attempt(pipeline, provider):
    settings = worker_settings(provider)
    before = speech_attempts(provider, "success")
    before_duration = speech_durations(provider, "success")

    def handler(request):
        expected_request(provider, request)
        return success_response(provider)

    reports, uploads = await pipeline(settings, handler)

    assert uploads == [AUDIO]
    assert reports[-1] == (
        "complete",
        {
            "object_ref": f"podpost-test/{CONVERSION_ID}/podpost_audio",
            "media_type": "audio/mpeg",
            "size_bytes": len(AUDIO),
            "checksum": hashlib.sha256(AUDIO).hexdigest(),
        },
    )
    assert speech_attempts(provider, "success") == before + 1
    assert speech_durations(provider, "success") == before_duration + 1


SCENARIOS = [
    # id, response factory, reported code, outcome, error_type, status_class, attempts
    (
        "auth",
        lambda p: error_response(p, 401),
        "provider_rejected_request",
        "client_error",
        "authentication",
        "4xx",
        1,
    ),
    (
        "rate_limit",
        lambda p: error_response(p, 429),
        "provider_rejected_request",
        "client_error",
        "rate_limited",
        "4xx",
        1,
    ),
    (
        "server_error",
        lambda p: error_response(p, 503),
        "provider_unavailable",
        "server_error",
        "server_error",
        "5xx",
        2,
    ),
    ("timeout", None, "processing_timeout", "timeout", "timeout", "none", 2),
    (
        "malformed",
        malformed_response,
        "synthesis_failed",
        "invalid_response",
        "invalid_response",
        "none",
        1,
    ),
]


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize(
    ("scenario", "factory", "code", "outcome", "error_type", "status_class", "attempts"),
    SCENARIOS,
    ids=[s[0] for s in SCENARIOS],
)
async def test_failures_map_to_safe_codes_and_per_attempt_metrics(
    pipeline, provider, scenario, factory, code, outcome, error_type, status_class, attempts
):
    settings = worker_settings(provider, max_attempts=2)
    before_attempts = speech_attempts(provider, outcome, status_class)
    before_failures = speech_failures(provider, error_type, status_class)
    calls = []

    def handler(request):
        expected_request(provider, request)
        calls.append(request)
        if factory is None:
            raise httpx.ReadTimeout("fixture timeout", request=request)
        return factory(provider)

    reports, uploads = await pipeline(settings, handler)

    assert len(calls) == attempts
    assert reports[-1] == ("fail", {"code": code})
    assert uploads == []
    assert speech_attempts(provider, outcome, status_class) == before_attempts + attempts
    assert speech_failures(provider, error_type, status_class) == before_failures + attempts


async def test_retry_then_success_records_each_attempt(pipeline):
    provider = "openai-compatible"
    settings = worker_settings(provider, max_attempts=2)
    before_fail = speech_attempts(provider, "server_error", "5xx")
    before_ok = speech_attempts(provider, "success")
    responses = iter([error_response(provider, 502), success_response(provider)])

    reports, _ = await pipeline(settings, lambda request: next(responses))

    assert reports[-1][0] == "complete"
    assert speech_attempts(provider, "server_error", "5xx") == before_fail + 1
    assert speech_attempts(provider, "success") == before_ok + 1


def text_attempts(outcome, status_class="none"):
    return sample(
        "podpost_integration_requests_total",
        service="worker",
        integration="text_provider",
        provider="openai-compatible",
        operation="text_preparation",
        outcome=outcome,
        status_class=status_class,
    )


@pytest.mark.parametrize(
    ("fixture", "outcome", "reported"),
    [
        ("openai_chat_completion.json", "success", "complete"),
        ("openai_chat_completion_malformed.json", "invalid_response", "fail"),
    ],
)
async def test_text_preparation_contract(pipeline, fixture, outcome, reported):
    settings = worker_settings(text_provider="openai-compatible", text_model="text-model")
    before = text_attempts(outcome)
    synthesized = []

    def handler(request):
        if request.url.path.endswith("/chat/completions"):
            body = json.loads(request.content)
            assert body["model"] == "text-model"
            assert body["messages"][-1]["content"] == "fixture chunk"
            return httpx.Response(200, json=fixture_json(fixture))
        synthesized.append(json.loads(request.content)["input"])
        return success_response("openai-compatible")

    reports, _ = await pipeline(settings, handler)

    assert reports[-1][0] == reported
    assert text_attempts(outcome) == before + 1
    if reported == "complete":
        assert synthesized == ["Prepared narration for the fixture chunk."]
