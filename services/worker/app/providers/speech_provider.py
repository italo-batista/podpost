from __future__ import annotations

import httpx

from app.config import WorkerSettings


async def synthesize_speech(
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
