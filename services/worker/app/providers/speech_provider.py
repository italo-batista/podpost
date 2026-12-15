from __future__ import annotations

import httpx

from app.config import WorkerSettings
from app.providers.deepgram import synthesize_deepgram


async def synthesize_speech(
    client: httpx.AsyncClient, settings: WorkerSettings, text: str
) -> bytes:
    if settings.speech_provider == "deepgram":
        return await synthesize_deepgram(client, settings, text)
    if settings.speech_provider != "openai-compatible":
        raise ValueError("Unsupported speech provider")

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
