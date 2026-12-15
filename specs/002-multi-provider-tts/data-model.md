# Data Model: Multi-Provider Speech Synthesis

## DeploymentSpeechConfiguration

One configuration belongs to one application deployment and selects the provider used for every PDF conversion.

| Field | Rules |
|---|---|
| `speech_provider` | Required enum: `openai-compatible` or `deepgram`. |
| `speech_model` | Required non-empty provider model identifier; for Deepgram, includes voice and language. |
| `speech_voice` | Existing OpenAI-compatible voice setting; Deepgram selects voice through `speech_model`. |
| `speech_endpoint` | Required provider base URL; HTTPS outside local development. |
| `speech_provider_api_key` | Required secret; never exposed publicly, logged, or included in `config_version()`. |
| `provider_display_name` | Required public label; must identify the configured external provider. |
| `text_provider` | Optional existing setting; must be unset when `speech_provider` is `deepgram`. |
| `text_model` | Required when `text_provider` is set; must be unset for Deepgram deployments in this release. |
| `config_version` | Existing fingerprint includes deployment ID, provider, model, voice, and endpoint; excludes credentials. |

## Conversion

Reuse the existing conversion record and lifecycle; do not add provider-specific database fields. Only the failure field relevant to normalized provider errors is specified here; the existing lifecycle and artifact metadata remain outside this feature's data-model scope.

| Field | Rules |
|---|---|
| `failure_code` | Existing safe code allowlist; never contains raw provider messages. |

## GeneratedAudio

The existing artifact metadata remains unchanged; only the media type relevant to the provider contract is specified here.

| Field | Rules |
|---|---|
| `media_type` | Constant `audio/mpeg` for both supported providers. |

The worker receives MP3 bytes from either provider and joins synthesized chunks using the current flow. The existing worker continues to manage conversion lifecycle and artifact metadata; this feature adds no provider-specific fields or changes to that contract. The object remains private and temporary under existing retention behavior.

## Failure Mapping

| Condition | `Conversion.failure_code` |
|---|---|
| Provider HTTP 5xx or transport failure | `provider_unavailable` |
| Provider rejects credentials or request | `provider_rejected_request` |
| Provider request times out | `processing_timeout` |
| Empty/invalid audio or other synthesis failure | `synthesis_failed` |

No schema migration is required.
