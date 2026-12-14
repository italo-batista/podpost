# Implementation Plan: PDF Audiobook

**Branch**: `001-pdf-audiobook` | **Date**: 2026-12-14 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-pdf-audiobook/spec.md`; user-selected Python, Kubernetes, Docker, TypeScript, React, reusable layout components, drag-and-drop interactions with live updates, and FastAPI REST API.

## Summary

Deliver a browser application that accepts PDFs by drag-and-drop or file selection and returns a completed audiobook. A TypeScript/React frontend uses Material UI for reusable layout and accessible components, with `react-dropzone` for file input. A public Python/FastAPI REST API validates uploads, owns conversion metadata, and exposes live status through Server-Sent Events. A separate Python worker consumes durable jobs, extracts text, and calls deployment-configured AI provider adapters to prepare text when configured and synthesize speech. PostgreSQL stores job metadata; a private S3-compatible object store retains temporary files; RabbitMQ separates long-running conversion work from interactive requests. Each independent Helm release gets its own host and isolated credentials, database, queue namespace, and object-storage scope. No central multi-deploy control plane is included.

## Technical Context

**Language/Version**: Python 3.12+ for API and worker; TypeScript 5.x with Node.js 24 LTS for frontend build.

**Primary Dependencies**: FastAPI; React; Material UI (MUI) for reusable layout and UI components; `react-dropzone` for PDF drag-and-drop; PostgreSQL; RabbitMQ; private S3-compatible object storage; Helm and Kubernetes Gateway API.

**Storage**: PostgreSQL for conversion metadata only; private object storage for temporary PDFs and completed audio, with automatic expiration. The message broker carries job identifiers and configuration references, not document contents.

**Testing**: `pytest` for Python unit, integration, and contract tests; Vitest and React Testing Library for frontend behavior; Playwright for browser flows; OpenAPI/schema validation and Kubernetes manifest linting for public/internal contracts and deployment configuration.

**Target Platform**: Linux containers on Kubernetes. Local Kubernetes development uses `kind`; deployment exposes independently configured hostnames through a Gateway API implementation available in the target cluster.

**Project Type**: Multi-service web application (React web, FastAPI API, Python conversion worker).

**Performance Goals**: Meet spec SC-001 for 95% of compatible documents up to 30 pages within 10 minutes when configured providers are available. Reflect available state/progress changes in the browser within 3 seconds for at least 95% of conversions. Keep upload requests responsive by queueing conversion work rather than processing it in the request.

**Constraints**: Validate upload size before accepting work; treat document bytes and extracted text as untrusted and sensitive; parse PDFs in a resource-limited, non-privileged worker; restrict worker network egress to configured model providers and required internal/object-storage services. Never put provider credentials in browser responses, container images, or committed deployment values. Fail readiness when required provider or infrastructure configuration is invalid. Publish a result only after complete synthesis; expire temporary input/output objects after the configured download window (default: one hour). Apply per-deployment request and concurrency limits.

**Scale/Scope**: Multiple independently addressable releases, each configured with its own public hostname, AI provider/model settings, credentials, resource limits, and data-access scope. Initial product target is PDFs with selectable text and up to 30 pages for the stated conversion-time outcome; OCR, user accounts, centralized deployment management, and a visual page-layout editor are out of scope.

## Constitution Check

**Before Phase 0**

- **Pass — simplicity and boundaries**: The required service split is limited to the independently deployable web UI, public API, and long-running conversion worker. PDF parsing and AI-provider integrations remain worker adapters, not additional services. RabbitMQ, PostgreSQL, and object storage are infrastructure dependencies.
- **Pass — microservices ownership**: The API owns conversion metadata and state. The worker receives jobs through a versioned message contract and reports progress/results through authenticated internal API callbacks; it does not read or write the API database. Object storage is accessed through its storage contract and per-deployment scoped credentials.
- **Pass — security/privacy**: Uploads and extracted content are untrusted and sensitive. Files are private, temporary, and sent only to providers configured for the deployment. The UI discloses provider processing and links the operator's privacy policy. Per-deployment secrets are isolated, least-privilege, and never returned to browsers or error messages.
- **Pass — verifiability/reliability**: Contracts, service-boundary tests, provider failure handling, health/readiness checks, idempotent job handling, and end-to-end scenarios are planned. Partial audio is never exposed as complete.
- **Pass — deployment/reproducibility**: Each service is containerized; local development is Kubernetes-based; Helm values separate host/configuration from images. CI builds, tests, scans, and publishes versioned images, with deployment gated on readiness and rollback.
- **Pass — release metadata**: Implementation must add and maintain root `CHANGELOG.md` and `VERSION`, with CI checks before artifact publication.

**Post-Phase 1**: All gates pass. No constitution exception is proposed. Costs and operational complexity of broker/object storage are accepted to isolate long-running work, preserve temporary-file handling, and scale conversion capacity independently; simpler synchronous API processing was rejected because it couples user request availability to long-running AI calls.

## Project Structure

### Documentation (this feature)

```text
specs/001-pdf-audiobook/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── openapi.yaml
│   └── conversion-job.schema.json
├── checklists/
│   └── requirements.md
└── tasks.md                 # generated later by /speckit-tasks
```

### Source Code (repository root)

```text
apps/
└── web/
    ├── src/
    │   ├── app/             # routing, application shell, theme
    │   ├── components/      # shared layout, accessible upload and status UI
    │   └── features/
    │       ├── upload/
    │       └── conversion/
    └── tests/
services/
├── api/
│   ├── app/
│   │   ├── api/             # public REST/SSE and private worker callbacks
│   │   ├── application/     # conversion use cases
│   │   ├── domain/           # conversion states and policies
│   │   └── adapters/         # PostgreSQL, RabbitMQ, object storage
│   └── tests/
└── worker/
    ├── app/
    │   ├── consumer/
    │   ├── pipeline/         # PDF validation, text extraction, chunking
    │   └── providers/        # replaceable AI text and speech adapters
    └── tests/
contracts/
├── openapi.yaml
└── conversion-job.schema.json
deploy/
├── helm/audiobook/           # independently parameterized release per deploy
└── local/kind.yaml
docker/
├── web.Dockerfile
├── api.Dockerfile
└── worker.Dockerfile
tests/
└── e2e/
```

**Structure Decision**: The repository is greenfield (no application source or existing test/build conventions were present). Use three independently built and deployed application images. Keep public behavior in the FastAPI contract, conversion metadata/state in the API, and expensive orchestration/provider-specific code in the worker. Share only versioned public/internal contracts across service boundaries; do not share private service modules or a database. The component framework composes a fixed, responsive upload-and-progress experience; drag-and-drop means file input, not a user-editable page builder.

| Service | Capability ownership | Contract | Data ownership |
|---|---|---|---|
| Web | PDF selection, upload feedback, progress and download experience | Consumes public REST/SSE API | No persistent application data |
| API | Conversion intake, validation, status lifecycle, and download authorization | Public REST/SSE; authenticated internal worker callbacks; publishes versioned job messages | Owns conversion metadata and state in its PostgreSQL database; owns no worker internals |
| Worker | PDF/text processing, audio synthesis, and provider-specific integration | Consumes versioned job messages; calls provider APIs and internal API callbacks | No authoritative job database; extracted text is ephemeral, and private artifacts use the deployment-scoped object-storage contract |

## Decisions and Trade-offs

1. **Keep one deployment unit per public hostname, without a control plane.** Each Helm release has a unique hostname and references its own model selection, credentials, limits, and policy page. Resource-level isolation is enforced for database credentials/database, broker virtual host/queues, object-storage bucket or prefix, and Kubernetes namespace. This directly supports independent deploys without adding a separate administration product.
2. **Use a bounded asynchronous worker boundary.** FastAPI validates and registers jobs; RabbitMQ carries only job IDs and versioned references; workers acknowledge jobs after durable progress/result reporting. The API alone writes conversion state. Retries are bounded and idempotent; terminal failures are explicit. This adds broker operations but prevents provider latency from tying up upload requests and lets worker capacity scale separately.
3. **Use persistent metadata and private temporary object storage.** PostgreSQL stores opaque job identifiers, lifecycle/status, safe progress, and artifact references, not PDF text. The object store holds only encrypted, private, time-limited input/output objects; lifecycle expiry is a backstop to explicit cleanup. Downloads are available only after success and for the configured retention window.
4. **Use REST for commands/resources and SSE for one-way live progress.** `POST` creates a conversion, `GET` reads its status, and an audio resource is available after completion. A same-origin SSE endpoint emits persisted status/progress snapshots; a reconnecting client can recover from a lost stream by fetching the conversion resource. This is simpler than bidirectional WebSockets for a server-to-browser progress stream.
5. **Use replaceable AI-provider adapters with deployment-time settings.** Worker-owned business contracts describe text preparation and speech synthesis; provider/model/base URL/credentials are selected per release. The initial implementation is bounded to provider APIs supported by the chosen adapters; unsupported model/provider combinations fail deployment validation/readiness rather than silently falling back. Provider-specific code stays outside API and conversion policy.
6. **Use MUI plus `react-dropzone` for the frontend.** MUI supplies reusable, accessible layout/form/status components; `react-dropzone` provides the file-drop interaction and validation hooks. A keyboard-accessible file chooser remains available. No drag-and-drop page composition framework is added because it would solve a different problem.
7. **Use Docker images and a Helm chart per installation.** API, worker, and web images are versioned and built independently. Chart values identify public host, public provider labels, policy URL, model names, resource limits, storage/broker references, and externally provisioned secret references; secret values are not stored in chart defaults. Use Gateway API routes for hostname/TLS and rely on a Gateway controller supplied by the target cluster.
8. **Use anonymous capability access for v1, not a user-account subsystem.** A conversion receives an unguessable opaque identifier used to view its status/download until expiration. Rate/concurrency limits, short retention, HTTPS, no-store responses, restrictive referrer policy, and redaction of capability IDs from logs limit exposure and abuse. Add accounts only if product requirements later demand persistent user libraries or cross-device history.
9. **Keep the document-processing trust boundary narrow.** Treat browser-provided file metadata and every PDF as untrusted; enforce byte/page/time/memory limits, use a non-root worker with no unnecessary filesystem or network access, and allow outbound calls only to deployment-configured providers and required infrastructure. Validate operator-configured provider endpoints at startup and keep TLS enabled outside local development.

## Complexity Tracking

No constitution violations. The extra queue and worker are the smallest justified boundary for independently deployable, long-running conversion work; no separate model gateway, OCR service, or deployment-management service is introduced.
