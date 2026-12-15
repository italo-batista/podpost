from __future__ import annotations

import httpx

from app.config import WorkerSettings


async def prepare_text(client: httpx.AsyncClient, settings: WorkerSettings, text: str) -> str:
    if not settings.text_provider:
        return text
    endpoint = settings.speech_endpoint.rstrip("/") + "/chat/completions"
    response = await client.post(
        endpoint,
        headers={"Authorization": f"Bearer {settings.speech_provider_api_key}"},
        json={
            "model": settings.text_model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Prepare the supplied document text for natural narration. "
                        "Preserve all facts and meaning."
                    ),
                },
                {"role": "user", "content": text},
            ],
        },
    )
    response.raise_for_status()
    result = response.json()["choices"][0]["message"]["content"]
    if not isinstance(result, str) or not result.strip():
        raise ValueError("Text provider returned no prepared text")
    return result
