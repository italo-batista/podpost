"""Optional OpenAI-compatible narration text preparation."""

from __future__ import annotations

import httpx

from app.config import WorkerSettings
from app.observability import observe_integration


async def prepare_text(client: httpx.AsyncClient, settings: WorkerSettings, text: str) -> str:
    """Rewrite a chunk for narration, or return it unchanged when no text provider is set.

    Uses the speech endpoint and credential (``/chat/completions``). Each call is one
    ``text_provider`` / ``text_preparation`` integration attempt; callers own retries.
    Raises ``httpx.HTTPError`` on transport/HTTP failures and ``ValueError``/``KeyError``
    when the response has no usable text.
    """
    if not settings.text_provider:
        return text
    with observe_integration("text_provider", "text_preparation", settings.text_provider):
        return await _request_prepared_text(client, settings, text)


async def _request_prepared_text(
    client: httpx.AsyncClient, settings: WorkerSettings, text: str
) -> str:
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
