"""Speech synthesis dispatch for the deployment-selected provider."""

from __future__ import annotations

import httpx

from app.config import WorkerSettings
from app.observability import observe_integration
from app.providers.deepgram import synthesize_deepgram

SUPPORTED_SPEECH_PROVIDERS = ("openai-compatible", "deepgram")


async def synthesize_speech(
    client: httpx.AsyncClient, settings: WorkerSettings, text: str
) -> bytes:
    """Synthesize one text chunk to MP3 bytes with the configured provider.

    Each call is one provider attempt and is measured as a ``speech_provider`` /
    ``speech_synthesis`` integration sample; callers own retries.

    Raises:
        httpx.HTTPStatusError: The provider returned a non-2xx response.
        httpx.TransportError: The request could not be completed (including timeouts).
        ValueError: The provider is unsupported or returned an empty or non-MP3 body.
    """
    if settings.speech_provider not in SUPPORTED_SPEECH_PROVIDERS:
        raise ValueError("Unsupported speech provider")
    with observe_integration("speech_provider", "speech_synthesis", settings.speech_provider):
        if settings.speech_provider == "deepgram":
            return await synthesize_deepgram(client, settings, text)
        return await _synthesize_openai_compatible(client, settings, text)


async def _synthesize_openai_compatible(
    client: httpx.AsyncClient, settings: WorkerSettings, text: str
) -> bytes:
    endpoint = settings.speech_endpoint.rstrip("/") + "/audio/speech"
    response = await client.post(
        endpoint,
        headers={"Authorization": f"Bearer {settings.speech_provider_api_key}"},
        json={
            "model": settings.speech_model,
            "voice": settings.speech_voice,
            "input": text,
            "response_format": "mp3",
        },
    )
    response.raise_for_status()
    if not response.content:
        raise ValueError("Speech provider returned an empty audio result")
    return response.content
