"""Shared fixtures for worker integration tests.

The real conversion pipeline, provider adapters, storage adapter, and consumer run with
only their network clients replaced. An autouse guard makes any un-intercepted HTTPX
request fail, so a test can never reach a live (paid) provider.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from app.config import WorkerSettings
from app.observability import REGISTRY

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "providers"
PROVIDER_ENDPOINTS = {
    "openai-compatible": "https://openai-compatible.provider.invalid/v1",
    "deepgram": "https://deepgram.provider.invalid/v1",
}
SPEECH_MODELS = {"openai-compatible": "voice-model", "deepgram": "aura-2-thalia-en"}


def sample(name: str, **labels: str) -> float:
    """Current value of one metric sample, or 0 when the series does not exist yet."""
    return REGISTRY.get_sample_value(name, labels) or 0.0


def fixture_json(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def worker_settings(provider: str = "openai-compatible", **overrides) -> WorkerSettings:
    values = {
        "deployment_id": "podpost-test",
        "broker_url": "amqp://guest:guest@broker.invalid/",
        "worker_token": "worker-secret",
        "internal_api_url": "http://podpost-api.invalid:8000",
        "object_storage_endpoint": "http://minio:9000",
        "object_storage_bucket": "podpost",
        "object_storage_access_key": "access",
        "object_storage_secret_key": "secret",
        "speech_provider": provider,
        "speech_model": SPEECH_MODELS[provider],
        "speech_endpoint": PROVIDER_ENDPOINTS[provider],
        "speech_provider_api_key": "fixture-key-not-a-credential",
        "max_attempts": 2,
    }
    values.update(overrides)
    return WorkerSettings(_env_file=None, **values)


@pytest.fixture(autouse=True)
def block_real_http(monkeypatch):
    async def refuse(self, request):
        raise AssertionError(f"Un-intercepted outbound request to {request.url.host}")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", refuse)
