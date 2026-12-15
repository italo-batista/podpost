import json

import httpx
import pytest

from app.config import WorkerSettings
from app.providers.speech_provider import synthesize_speech


def settings(**overrides):
    values = {
        "speech_provider": "openai-compatible",
        "speech_model": "voice-model",
        "speech_endpoint": "https://api.example.com/v1",
        "speech_provider_api_key": "provider-secret",
    }
    values.update(overrides)
    return WorkerSettings(**values)


@pytest.mark.asyncio
async def test_openai_compatible_request_keeps_existing_defaults_and_contract():
    async def handler(request):
        assert request.method == "POST"
        assert str(request.url) == "https://api.example.com/v1/audio/speech"
        assert request.headers["authorization"] == "Bearer provider-secret"
        assert json.loads(request.content) == {
            "model": "voice-model",
            "voice": "alloy",
            "input": "hello",
            "response_format": "mp3",
        }
        return httpx.Response(200, headers={"content-type": "audio/mpeg"}, content=b"ID3audio")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await synthesize_speech(client, settings(), "hello")

    assert result == b"ID3audio"


@pytest.mark.asyncio
async def test_deepgram_request_uses_token_auth_and_model_voice_selection():
    async def handler(request):
        assert request.method == "POST"
        assert str(request.url) == (
            "https://api.deepgram.com/v1/speak?model=aura-2-thalia-en"
        )
        assert request.headers["authorization"] == "Token provider-secret"
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == {"text": "hello"}
        return httpx.Response(200, headers={"content-type": "audio/mpeg"}, content=b"ID3audio")

    config = settings(
        speech_provider="deepgram",
        speech_model="aura-2-thalia-en",
        speech_endpoint="https://api.deepgram.com/v1",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await synthesize_speech(client, config, "hello")

    assert result == b"ID3audio"


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["openai-compatible", "deepgram"])
async def test_provider_http_failures_are_raised(provider):
    async def handler(_request):
        return httpx.Response(503, text="provider internals")

    config = settings(
        speech_provider=provider,
        speech_endpoint=(
            "https://api.deepgram.com/v1"
            if provider == "deepgram"
            else "https://api.example.com/v1"
        ),
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            await synthesize_speech(client, config, "hello")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("content_type", "content"),
    [("application/json", b'{"error":"bad"}'), ("audio/mpeg", b"")],
)
async def test_deepgram_rejects_invalid_audio_response(content_type, content):
    async def handler(_request):
        return httpx.Response(200, headers={"content-type": content_type}, content=content)

    config = settings(
        speech_provider="deepgram",
        speech_model="aura-2-thalia-en",
        speech_endpoint="https://api.deepgram.com/v1",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ValueError):
            await synthesize_speech(client, config, "hello")
