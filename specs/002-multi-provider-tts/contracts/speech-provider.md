# Speech Provider Contract

## Purpose and Ownership

The conversion worker owns calls to configured text-to-speech providers. The API and web app do not call provider endpoints. The worker's provider boundary accepts prepared text and returns complete MP3 bytes or raises an error that the conversion pipeline maps to an existing safe failure code.

## Selection and Configuration

- `SPEECH_PROVIDER` is selected per deployment and accepts `openai-compatible` or `deepgram`.
- A conversion request cannot select or override a provider.
- `SPEECH_MODEL`, `SPEECH_ENDPOINT`, and `SPEECH_PROVIDER_API_KEY` are deployment settings; secrets remain in the existing secret mechanism.
- `PROVIDER_DISPLAY_NAME` is the public label exposed through the existing `GET /api/v1/config` `providers` field.
- `TEXT_PROVIDER` and `TEXT_MODEL` must be unset with Deepgram until text preparation has independent endpoint and credential settings.
- Provider/configuration errors must not expose secret values or raw provider response bodies.

## Provider Requests

### OpenAI-Compatible (Existing)

- Method/path: `POST {SPEECH_ENDPOINT}/audio/speech`
- Authentication: `Authorization: Bearer {SPEECH_PROVIDER_API_KEY}`
- JSON fields: `model`, `voice`, `input`, `response_format: "mp3"`
- Result: non-empty MP3 bytes

The existing request shape, model/voice defaults, timeout, retry policy, and public conversion behavior remain unchanged.

### Deepgram

- Method/path: `POST {SPEECH_ENDPOINT}/speak?model={SPEECH_MODEL}`
- Default base endpoint: `https://api.deepgram.com/v1`
- Authentication: `Authorization: Token {SPEECH_PROVIDER_API_KEY}`
- Content type: `application/json`
- JSON body: `{"text": "<prepared text>"}`
- Result: non-empty `audio/mpeg` bytes
- Voice selection: encoded in Deepgram's configured model identifier; do not send the OpenAI `voice` field.

## Normalized Result and Errors

Both providers return audio bytes to the same worker pipeline. The worker reports completed audio through the existing internal completion contract as `audio/mpeg`; the public API and download behavior do not change.

Map failures through existing behavior:

- HTTP 5xx and network errors: `provider_unavailable`
- HTTP 4xx: `provider_rejected_request`
- timeout after bounded retries: `processing_timeout`
- empty/invalid audio or unclassified synthesis failure: `synthesis_failed`

Do not upload partial audio or expose raw provider error bodies. Do not silently fall back to another provider.

## Public API Compatibility

No OpenAPI schema change is expected. Continue to expose the provider's configured public label in `GET /api/v1/config`; continue to accept only a PDF in conversion requests and return the existing conversion resource, progress events, and MP3 download.
