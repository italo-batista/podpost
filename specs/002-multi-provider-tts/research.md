# Research: Multi-Provider Speech Synthesis

## Decisions

### Keep the existing Python worker stack

**Decision**: Implement provider selection and Deepgram request handling in the existing Python 3.12 worker, using its current asynchronous `httpx` client and Pydantic settings.

**Rationale**: The worker already owns PDF text extraction, chunk synthesis, retry behavior, MP3 assembly, storage, and conversion callbacks. A provider adapter keeps this behavior local and avoids a new service or SDK dependency.

**Alternatives considered**:

- Add a separate speech service: rejected because the worker already owns the conversion boundary and a second service adds deployment and contract overhead.
- Add the Deepgram SDK: rejected because the existing worker already uses `httpx` and the documented REST request is small.
- Build a generic provider plugin registry: rejected for a single additional provider; a small explicit dispatcher is easier to validate and maintain.

### Add Deepgram through a provider-specific adapter

**Decision**: Keep the current OpenAI-compatible request unchanged and add an isolated Deepgram REST adapter. Both return MP3 bytes to the existing conversion pipeline.

**Rationale**: The existing provider sends `POST /audio/speech`, uses Bearer authorization, and sends `model`, `voice`, `input`, and `response_format`. Deepgram documents `POST https://api.deepgram.com/v1/speak?model=...`, `Authorization: Token ...`, a JSON `text` field, and an MP3 audio response. These wire contracts differ, but both fit the worker's current `bytes` output boundary.

**Alternatives considered**:

- Force Deepgram through the OpenAI-compatible payload: rejected because its documented path, authentication scheme, and request body differ.
- Normalize at the public API: rejected because provider requests are an internal worker concern and the public conversion result is already provider-neutral.

### Preserve existing public and persistence contracts

**Decision**: Keep the current public `/api/v1/config`, PDF conversion, progress, failure, and MP3 download schemas. Reuse the public `providers` label and existing conversion failure codes. Add no database migration.

**Rationale**: The app already discloses a configured provider label before upload, publishes only completed `audio/mpeg` artifacts, and stores deployment-specific provider settings outside conversion records. `config_version()` already includes the speech provider, model, voice, and endpoint, so queued work remains tied to its selected settings.

**Alternatives considered**:

- Add a provider field to each conversion or public request: rejected because the provider is deployment-selected and users cannot override it.
- Return provider-specific output or errors: rejected because existing conversions use one MP3 artifact and the API already has safe common failure codes.

### Reject optional text preparation with Deepgram in this release

**Decision**: Keep the optional text-preparation behavior unchanged for the existing OpenAI-compatible provider. Reject configuration that enables it together with Deepgram.

**Rationale**: `prepare_text()` currently sends `/chat/completions` requests to `speech_endpoint` using `speech_provider_api_key`. Deepgram's TTS endpoint does not satisfy that current text-generation contract. A separate text endpoint, credentials, and provider selection would expand deployment scope beyond this TTS addition.

**Alternatives considered**:

- Add independent text-provider endpoint and secret settings: deferred because the feature does not require changing text preparation.
- Silently skip text preparation for Deepgram: rejected because configured behavior must not be hidden or changed without notice.

## Local System Findings

- The project uses Python 3.12, FastAPI, Pydantic Settings, `httpx`, React/TypeScript, PostgreSQL, RabbitMQ, S3-compatible temporary storage, Docker, and Kubernetes/Helm.
- `services/worker/app/providers/speech_provider.py` currently performs OpenAI-compatible TTS and returns MP3 bytes.
- `services/worker/app/pipeline/convert.py` performs bounded retries, reports progress, concatenates synthesized chunks, stores completed audio, and maps provider failures to safe conversion codes.
- `services/api/app/adapters/config.py` and `services/worker/app/config.py` each validate deployment settings. Keep validation consistent at both service boundaries.
- `services/api/app/adapters/config.py::public_configuration()` already exposes `provider_display_name` through `providers`; the web upload page displays those labels before PDF upload.
- Helm currently constrains `speechProvider` to `openai-compatible` and injects one provider key through a Kubernetes Secret. The chart and local deployment values need to admit `deepgram`.
- The existing API contract uses `audio/mpeg`, and existing storage and conversion records do not persist provider-specific result data.

## External Reference

- [Deepgram Text-to-Speech REST API](https://developers.deepgram.com/docs/text-to-speech): documents the `/v1/speak` request, `Authorization: Token`, JSON `text`, MP3 output, and model selection.
- [Deepgram TTS models and voices](https://developers.deepgram.com/docs/tts-models): documents the model identifier format and available language/voice combinations.

Deepgram's documented endpoint is not OpenAI-compatible; use these details only in its provider adapter. Confirm model and voice availability against Deepgram's current documentation when configuring a deployment.
