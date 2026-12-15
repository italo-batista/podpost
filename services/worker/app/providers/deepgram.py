from __future__ import annotations

import httpx

from app.config import WorkerSettings


async def synthesize_deepgram(
    client: httpx.AsyncClient, settings: WorkerSettings, text: str
) -> bytes:
    response = await client.post(
        settings.speech_endpoint.rstrip("/") + "/speak",
        params={"model": settings.speech_model},
        headers={"Authorization": f"Token {settings.speech_provider_api_key}"},
        json={"text": text},
    )
    response.raise_for_status()
    media_type = response.headers.get("content-type", "").split(";", maxsplit=1)[0].strip()
    if media_type.lower() != "audio/mpeg":
        raise ValueError("Speech provider returned a non-MP3 audio result")
    if not response.content:
        raise ValueError("Speech provider returned an empty audio result")
    return response.content
