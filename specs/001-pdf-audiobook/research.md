# Research: PDF Audiobook

**Date**: 2026-12-14
**Scope**: Resolve technology and boundary decisions from the feature request and project constitution.

## Decisions

### Async conversion and file upload

- **Decision**: Accept uploads through FastAPI's file-upload support using spooled/streamed file handling, validate size and actual PDF structure before enqueueing, then process asynchronously in a separate worker through RabbitMQ. Store document bytes only in private object storage; queue messages contain identifiers/references.
- **Rationale**: FastAPI documents that `UploadFile` uses a spooled file and avoids loading the entire upload into memory. RabbitMQ work queues are designed to move resource-intensive, long-running work out of a web request and distribute it across workers. The PDF remains untrusted even after extension/MIME checks; parsing and provider calls occur after limits and compatibility checks.
- **Alternatives considered**: Read the complete file into memory and convert synchronously in the request. Rejected because it consumes memory proportional to file size and couples request duration/availability to model latency.
- **Sources**: [FastAPI request files](https://fastapi.tiangolo.com/tutorial/request-files/); [RabbitMQ work queues](https://www.rabbitmq.com/tutorials/tutorial-two-python).

### Frontend and drag-and-drop

- **Decision**: TypeScript + React, with Material UI for reusable responsive layout/form/status components and `react-dropzone` for drag-and-drop PDF selection. Keep the native accessible file-selection alternative and clear validation feedback. "Drag-and-drop layout" is interpreted as dragging a PDF into an upload area, not rearranging the page's widgets.
- **Rationale**: Material UI offers production-ready React components and customization for a consistent composed layout; `react-dropzone` is a hooks-first React file-drop library with validation and markup control. Avoid creating a page-builder experience not justified by the audiobook use case.
- **Alternatives considered**: Custom drag/drop handlers and custom design system. Rejected for the first iteration because it duplicates interaction and layout primitives without demonstrated value.
- **Sources**: [Material UI overview](https://mui.com/material-ui/getting-started/); [react-dropzone documentation](https://react-dropzone.js.org/).

### Real-time progress

- **Decision**: Use Server-Sent Events (SSE) for one-way progress/status updates and ordinary REST resources for submission, status recovery, and completed audio.
- **Rationale**: Browser `EventSource` supports a server-to-client event stream over HTTP and reconnect behavior; the client does not need to send data through the stream. Persisting status in the API-owned database lets a client recover by reading the resource after reconnect.
- **Alternatives considered**: WebSockets. Rejected because the initial interaction is server-to-browser progress, not bidirectional messaging. Periodic browser polling alone does not meet the requested live-feedback experience as directly.
- **Sources**: [MDN: Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events).

### Service boundaries and state ownership

- **Decision**: Three application services: React web, FastAPI API, and Python conversion worker. API owns job state and public REST/SSE contracts; worker consumes versioned broker messages and reports progress/results through authenticated internal API contracts. PostgreSQL is API-owned; worker never queries or writes its tables. Object storage is accessed only through its published storage interface and per-deployment credentials.
- **Rationale**: The API and worker change/scale for distinct reasons, and the worker is a clear failure and resource boundary for parsing and model calls. The web client can evolve and deploy without changing server internals. No extra OCR, AI gateway, or control-plane service is justified by this scope.
- **Alternatives considered**: Synchronous conversion inside FastAPI; separate service for each provider or processing stage. Rejected due to request-path fragility and unnecessary operational boundaries.
- **Sources**: [RabbitMQ work queues](https://www.rabbitmq.com/tutorials/tutorial-two-python); [FastAPI file uploads](https://fastapi.tiangolo.com/tutorial/request-files/).

### Per-deployment configuration and secrets

- **Decision**: Install a separately parameterized Helm release and namespace for each hostname. Give each release distinct database credentials/database, broker virtual host/queues, object-storage scope, and AI provider secrets. Configuration validation blocks readiness if mandatory values are missing or invalid. Put only non-secret model/provider labels and references in versioned values; inject credentials from the cluster's secret manager.
- **Rationale**: Kubernetes Secrets are intended for confidential configuration, but Kubernetes documents that they are unencrypted in etcd by default and require encryption-at-rest and least-privilege RBAC (or an external secret store). Host-based routing provides independently addressable deployments. Secret scopes and independent data namespaces reduce cross-deployment impact.
- **Alternatives considered**: A shared global configuration/control plane and shared broad credentials. Rejected because they create cross-deployment coupling and increase blast radius; embedding keys in images or committed values is prohibited.
- **Sources**: [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/); [Kubernetes Ingress hostname routing](https://kubernetes.io/docs/concepts/services-networking/ingress/).

### Host routing and container delivery

- **Decision**: Build separate versioned Docker-compatible images for web, API, and worker; use multi-stage builds where useful. Deploy each release with Helm and Kubernetes Gateway API hostname/TLS routes, plus health/readiness checks and resource requests/limits. Use a local `kind` cluster for the documented container-and-Kubernetes workflow.
- **Rationale**: Docker multi-stage builds can exclude build-only tooling from final images. Kubernetes Deployments provide declarative rollout, scaling, and rollback. Kubernetes currently recommends Gateway API over the frozen Ingress API; the controller remains an environment-level dependency.
- **Alternatives considered**: A single combined application image and manual per-environment manifests. Rejected because independent service deployments and repeatable per-host configuration are constitutional requirements.
- **Sources**: [Docker multi-stage builds](https://docs.docker.com/build/building/multi-stage/); [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/); [Kubernetes Ingress/Gateway API note](https://kubernetes.io/docs/concepts/services-networking/ingress/).

### Sensitive document handling and abuse control

- **Decision**: Treat PDFs, extracted text, audio, filenames, and opaque download identifiers as sensitive. Do not retain extracted text in job metadata. Keep objects private and temporary, apply explicit deletion plus storage lifecycle expiry, redact capability IDs and credentials from logs, disclose the configured external providers before upload, and enforce per-deployment upload/rate/concurrency limits.
- **Rationale**: Content may be confidential and is sent to external AI providers. Limits constrain cost and resource exhaustion. The deployment operator supplies a public privacy policy and controls provider choice. PDFs and provider endpoints are untrusted inputs at their respective boundaries; workers run non-privileged with bounded resources and restricted egress.
- **Alternatives considered**: Persistent user document library and account system. Rejected because the spec requests temporary conversion/download, not a library or cross-device history.
- **Sources**: [Kubernetes Secrets security guidance](https://kubernetes.io/docs/concepts/configuration/secret/); [FastAPI upload handling](https://fastapi.tiangolo.com/tutorial/request-files/).

## Decisions Resolved

- The first release is scoped to selectable-text PDFs; OCR is excluded.
- Per-deployment configuration is delivered at deploy time; there is no central deployment console.
- Provider implementations are replaceable adapters. A release must configure a provider/model supported by its deployed adapters; no implicit provider/model fallback is allowed.
- The application has no user accounts in v1; conversion access is temporary and capability-based, constrained by expiry and rate limits.
- The local Kubernetes cluster uses `kind`; the target cluster must provide a Gateway API controller. Exact hosted cloud provider and production secret manager remain deployment-environment choices, not application dependencies.
