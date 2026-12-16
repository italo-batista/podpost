"""API wiring: configuration, routing, persistence, and request/conversion metrics."""

from __future__ import annotations

import hashlib

import pytest

from app.adapters.config import Settings
from app.main import app
from tests.integration.conftest import sample
from tests.test_upload_validation import text_pdf

pytestmark = pytest.mark.integration

WORKER = {"Authorization": "Bearer worker-secret"}
CONVERSION_ROUTE = "/api/v1/conversions/{conversion_id}"


def http(name: str, operation: str, method: str, status_class: str) -> float:
    return sample(
        name,
        service="api",
        provider="none",
        operation=operation,
        method=method,
        status_class=status_class,
    )


def conversions(provider: str, outcome: str, error_type: str) -> float:
    return sample(
        "podpost_conversions_total",
        service="api",
        provider=provider,
        operation="pdf_to_mp3",
        outcome=outcome,
        error_type=error_type,
    )


def conversion_durations(provider: str, outcome: str) -> float:
    return sample(
        "podpost_conversion_duration_seconds_count",
        service="api",
        provider=provider,
        operation="pdf_to_mp3",
        outcome=outcome,
    )


def upload(client) -> str:
    response = client.post(
        "/api/v1/conversions", files={"file": ("doc.pdf", text_pdf(), "application/pdf")}
    )
    assert response.status_code == 202, response.text
    return response.json()["id"]


def store_audio(conversion_id: str) -> dict:
    audio = b"ID3integration-audio"
    key = f"podpost-test/{conversion_id}/podpost_audio"
    checksum = hashlib.sha256(audio).hexdigest()
    app.state.storage.objects[key] = (audio, "audio/mpeg", {"sha256": checksum})
    return {
        "object_ref": key,
        "media_type": "audio/mpeg",
        "size_bytes": len(audio),
        "checksum": checksum,
    }


def test_settings_load_from_environment(monkeypatch):
    environment = {
        "APP_ENVIRONMENT": "development",
        "PUBLIC_HOST": "podpost.local",
        "PROVIDER_DISPLAY_NAME": "Example Voice",
        "PRIVACY_POLICY_URL": "https://example.com/privacy",
        "SPEECH_PROVIDER": "deepgram",
        "SPEECH_MODEL": "aura-2-thalia-en",
        "SPEECH_ENDPOINT": "https://api.deepgram.com/v1",
        "PROVIDER_CREDENTIALS_REF": "podpost-provider/api-key",
        "DATABASE_URL": "sqlite+aiosqlite://",
        "BROKER_URL": "amqp://user:pass@localhost/",
        "OBJECT_STORAGE_ENDPOINT": "https://storage.example.com",
        "OBJECT_STORAGE_BUCKET": "podpost",
        "OBJECT_STORAGE_ACCESS_KEY": "access",
        "OBJECT_STORAGE_SECRET_KEY": "secret",
        "WORKER_TOKEN": "worker-secret",
        "MAX_UPLOAD_BYTES": "1024",
    }
    for name, value in environment.items():
        monkeypatch.setenv(name, value)

    settings = Settings(_env_file=None)

    assert settings.validation_errors() == []
    assert settings.speech_provider == "deepgram"
    assert settings.max_upload_bytes == 1024
    assert "secret" not in repr(settings)


def test_request_metrics_use_route_templates_and_skip_metrics_scrapes(client):
    before_404 = http("podpost_http_requests_total", CONVERSION_ROUTE, "GET", "4xx")
    before_ok = http("podpost_http_requests_total", "/api/v1/config", "GET", "2xx")
    before_unmatched = http("podpost_http_requests_total", "unmatched", "GET", "4xx")
    before_hist = http(
        "podpost_http_request_duration_seconds_count", "/api/v1/config", "GET", "2xx"
    )

    assert client.get("/api/v1/conversions/" + "x" * 43).status_code == 404
    assert client.get("/api/v1/config").status_code == 200
    assert client.get("/no-such-route").status_code == 404
    scrape = client.get("/metrics")

    assert scrape.status_code == 200
    assert scrape.headers["content-type"].startswith("text/plain")
    assert "podpost_http_requests_total" in scrape.text
    assert "x" * 43 not in scrape.text
    assert http("podpost_http_requests_total", CONVERSION_ROUTE, "GET", "4xx") == before_404 + 1
    assert http("podpost_http_requests_total", "/api/v1/config", "GET", "2xx") == before_ok + 1
    assert http("podpost_http_requests_total", "unmatched", "GET", "4xx") == before_unmatched + 1
    assert (
        http("podpost_http_request_duration_seconds_count", "/api/v1/config", "GET", "2xx")
        == before_hist + 1
    )
    assert http("podpost_http_requests_total", "/metrics", "GET", "2xx") == 0
    assert "/metrics" not in app.openapi()["paths"]


def test_dependency_failure_during_intake_counts_as_server_failure(client):
    async def broken_publish(job):
        raise ConnectionError("broker down")

    app.state.broker.publish = broken_publish
    route = "/api/v1/conversions"
    before_requests = http("podpost_http_requests_total", route, "POST", "5xx")
    before_failures = http("podpost_http_failures_total", route, "POST", "5xx")

    response = client.post(route, files={"file": ("doc.pdf", text_pdf(), "application/pdf")})

    assert response.status_code == 503
    assert response.json()["code"] == "conversion_unavailable"
    assert http("podpost_http_requests_total", route, "POST", "5xx") == before_requests + 1
    assert http("podpost_http_failures_total", route, "POST", "5xx") == before_failures + 1


def test_client_errors_are_not_server_failures(client):
    route = "/internal/v1/conversions/{conversion_id}/fail"
    before = http("podpost_http_failures_total", route, "POST", "4xx")

    response = client.post("/internal/v1/conversions/abc/fail", json={"code": "synthesis_failed"})

    assert response.status_code == 401
    assert http("podpost_http_requests_total", route, "POST", "4xx") >= 1
    assert http("podpost_http_failures_total", route, "POST", "4xx") == before


def test_completed_conversion_is_persisted_and_measured_exactly_once(client):
    before_count = conversions("openai-compatible", "success", "none")
    before_duration = conversion_durations("openai-compatible", "success")
    conversion_id = upload(client)
    assert len(app.state.broker.jobs) == 1

    progress = client.post(
        f"/internal/v1/conversions/{conversion_id}/progress",
        headers=WORKER,
        json={"stage": "synthesizing_audio", "progress_percent": 50},
    )
    assert progress.status_code == 204
    artifact = store_audio(conversion_id)
    for _ in range(2):  # the duplicate callback must be idempotent
        completed = client.post(
            f"/internal/v1/conversions/{conversion_id}/complete", headers=WORKER, json=artifact
        )
        assert completed.status_code == 204

    status = client.get(f"/api/v1/conversions/{conversion_id}").json()
    assert status["state"] == "completed"
    assert status["audio_url"].endswith("/audio")
    assert conversions("openai-compatible", "success", "none") == before_count + 1
    assert conversion_durations("openai-compatible", "success") == before_duration + 1


@pytest.mark.parametrize(
    ("code", "provider"),
    [("provider_unavailable", "openai-compatible"), ("no_extractable_text", "none")],
)
def test_failed_conversion_is_measured_once_with_bounded_labels(client, code, provider):
    before_count = conversions(provider, "failure", code)
    before_duration = conversion_durations(provider, "failure")
    conversion_id = upload(client)

    for _ in range(2):
        failed = client.post(
            f"/internal/v1/conversions/{conversion_id}/fail", headers=WORKER, json={"code": code}
        )
        assert failed.status_code == 204

    status = client.get(f"/api/v1/conversions/{conversion_id}").json()
    assert status["state"] == "failed"
    assert status["failure"]["code"] == code
    assert conversions(provider, "failure", code) == before_count + 1
    assert conversion_durations(provider, "failure") == before_duration + 1
    scrape = client.get("/metrics").text
    assert conversion_id not in scrape


def test_conversion_series_are_exposed_at_zero_on_startup(client):
    scrape = client.get("/metrics").text

    assert (
        'podpost_conversions_total{error_type="processing_timeout",operation="pdf_to_mp3",'
        'outcome="failure",provider="openai-compatible",service="api"}'
    ) in scrape
    assert (
        'podpost_conversions_total{error_type="unsupported_pdf",operation="pdf_to_mp3",'
        'outcome="failure",provider="none",service="api"}'
    ) in scrape
