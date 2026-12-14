# Data Model: PDF Audiobook

**Date**: 2026-12-14
**Owner**: FastAPI API service owns persistent conversion state. The worker processes jobs but does not access the API database.

## Classification and Retention

- **Sensitive content**: Original PDF, extracted text while in memory, and generated audio. Store only in private object storage; encrypt in transit and at rest; delete on terminal failure or after the configured download window. Default completed-audio download window: one hour.
- **Sensitive metadata**: Original filename, opaque conversion capability, provider error details, and object references. Persist only what is needed; never expose credentials or raw provider errors.
- **Operational metadata**: State, timestamps, safe progress stage, content length, and safe failure code. Retain only for the configured short job-history window, which must not exceed the document retention policy by default.

## Entities

### Conversion

One user request to turn a PDF into an audiobook.

| Field | Type | Rules |
|---|---|---|
| `id` | opaque random identifier | Unpredictable bearer capability; unique within a deployment; redact from logs |
| `created_at` | timestamp | Set by the API when accepted |
| `updated_at` | timestamp | Updated on every accepted state/progress change |
| `state` | enum | `queued`, `processing`, `completed`, `failed`, `expired`; transitions below |
| `config_version` | string | Immutable deployment configuration snapshot/reference accepted with the conversion |
| `progress_stage` | enum/string | Safe user-facing stage; no provider secret or extracted text |
| `progress_percent` | integer or null | 0–100 when provider/pipeline can report honest progress; otherwise null |
| `source_filename` | string | Sanitized display name only; never used as a storage path |
| `source_size_bytes` | integer | Positive and no greater than the deploy's configured maximum |
| `source_media_type` | string | Server-detected PDF type; client MIME type is untrusted |
| `source_object_ref` | opaque storage reference | Private and scoped to the deployment/job |
| `audio_object_ref` | opaque storage reference or null | Present only after successful synthesis |
| `audio_size_bytes` | integer or null | Positive only for a completed result |
| `failure_code` | safe enum/string or null | Allowlisted user-facing cause; raw provider detail remains private |
| `expires_at` | timestamp | Set from deployment retention configuration; must be after creation |

### Deployment Configuration

Configuration is external to the application database and unique to a release. It is assembled from non-secret values and secret references at deployment/startup.

| Field | Classification | Rules |
|---|---|---|
| `public_host` | public | Required valid hostname; must match the release route |
| `provider_display_name` | public | Safe label shown before upload |
| `privacy_policy_url` | public | Required HTTPS URL unless deployment explicitly serves an equivalent local policy |
| `text_provider` | internal configuration | Optional; provider adapter and model must be supported |
| `speech_provider` | internal configuration | Required; provider adapter and model must be supported |
| `provider_endpoint` | internal configuration | Operator-configured endpoint validated against the enabled provider adapter and outbound allowlist; use TLS except approved local development |
| `provider_credentials` | secret | Never returned by public API or logged; worker receives only required credentials |
| `max_upload_bytes` | internal configuration | Positive and enforced before enqueue |
| `max_requests` / `max_concurrent_conversions` | internal configuration | Positive limits applied per deployment |
| `artifact_retention_seconds` | internal configuration | Positive bounded duration; default one hour |
| `database`, `broker`, `object_storage` references | secret/internal | Unique credentials/scope per deployment; readiness fails closed if unavailable |

### Conversion Artifact

Temporary input PDF or generated audio stored outside the metadata database.

| Field | Type | Rules |
|---|---|---|
| `conversion_id` | opaque identifier | References exactly one conversion in the same deployment |
| `kind` | enum | `source_pdf` or `audiobook_audio` |
| `object_ref` | opaque storage reference | Private, not derived from user filename, access scoped to deployment |
| `media_type` | string | Server-detected for source; generated audio format for result |
| `size_bytes` | integer | Positive; source must respect deploy limit |
| `checksum` | string | Used to detect incomplete/corrupt transfer |
| `expires_at` | timestamp | Enforced by explicit cleanup and object-store lifecycle policy |

## State Transitions

```text
queued -> processing -> completed -> expired
                   \-> failed -> expired
```

- Creation validates the PDF and configuration before persisting `queued`.
- A worker may claim a queued job and report monotonic progress while processing.
- `completed` requires a fully written, validated audio object and its metadata. Partial output is not downloadable.
- `failed` records only an allowlisted safe error code/message. Retryable infrastructure failures may be requeued within a bounded retry policy; after exhaustion the state becomes `failed`. Source and partial output objects are deleted immediately on terminal failure; the safe failure record remains until metadata expiry.
- `expired` removes any remaining input/output artifacts and prevents further downloads. Repeated callbacks for terminal or expired jobs are rejected or treated idempotently; they cannot restore a completed result.

## Relationships

- A `Conversion` has one source `Conversion Artifact` and at most one completed audio artifact.
- A `Conversion` is processed using exactly one deployment's immutable-at-acceptance configuration snapshot/reference; a later model-config change does not silently alter an in-flight job.
- A `Deployment Configuration` scopes many conversions but is not a user-facing record or a shared tenant control plane.
