---

description: "Task list for PodPost implementation"
---

# Tasks: PodPost

**Input**: Design documents from `/specs/001-podpost/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: The feature specification defines acceptance scenarios and the constitution requires verifiable behavior, but does not explicitly require test-first implementation tasks. Include focused verification through implementation and quickstart validation tasks rather than standalone test-generation tasks.

**Organization**: Tasks are grouped by user story so each story can be implemented and verified independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel because it touches a different file and has no dependency on an incomplete task
- **[Story]**: User story label (US1, US2, or US3)
- Every task includes an exact file path

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Initialize the repository, application structure, dependencies, and release metadata.

- [X] T001 Create the multi-service source layout in apps/web/, services/api/, services/worker/, contracts/, deploy/, docker/, and tests/ per specs/001-podpost/plan.md
- [X] T002 [P] Initialize the Python API project and dependencies in services/api/pyproject.toml
- [X] T003 [P] Initialize the Python worker project and dependencies in services/worker/pyproject.toml
- [X] T004 [P] Initialize the React/TypeScript frontend project with React, Material UI, and react-dropzone dependencies in apps/web/package.json
- [X] T005 [P] Add Python formatting, linting, and test configuration in services/api/pyproject.toml and services/worker/pyproject.toml
- [X] T006 [P] Add frontend formatting and test configuration in apps/web/package.json
- [X] T007 Add root release metadata and CI-facing project commands in VERSION and CHANGELOG.md
- [X] T008 [P] Add API, worker, and web container build definitions in docker/api.Dockerfile, docker/worker.Dockerfile, and docker/web.Dockerfile
- [X] T009 [P] Add the local kind cluster topology in deploy/local/kind.yaml
- [X] T010 Copy the approved public and job contracts into root contracts/openapi.yaml and contracts/conversion-job.schema.json
- [X] T011 [P] Add root reproducibility instructions and commands in README.md

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Build the shared infrastructure required before any user-story feature can operate.

**CRITICAL**: No user-story implementation can begin until this phase is complete.

- [X] T012 Implement deployment configuration loading and fail-closed startup validation for data-model.md `Deployment Configuration.public_host`, `Deployment Configuration.provider_display_name`, `Deployment Configuration.privacy_policy_url`, `Deployment Configuration.text_provider`, `Deployment Configuration.speech_provider`, `Deployment Configuration.provider_endpoint`, `Deployment Configuration.provider_credentials`, `Deployment Configuration.max_upload_bytes`, `Deployment Configuration.max_requests`, `Deployment Configuration.max_concurrent_conversions`, and `Deployment Configuration.artifact_retention_seconds` in services/api/app/adapters/config.py and services/worker/app/config.py
- [X] T013 [P] Implement immutable data-model.md `Conversion.config_version` snapshot/reference handling in services/api/app/domain/conversion.py and services/worker/app/config.py
- [X] T014 Add PostgreSQL models and migrations for Conversion fields in data-model.md, including Conversion.id, Conversion.created_at, Conversion.updated_at, Conversion.state, Conversion.config_version, Conversion.progress_stage, Conversion.progress_percent, Conversion.source_filename, Conversion.source_size_bytes, Conversion.source_media_type, Conversion.source_object_ref, Conversion.audio_object_ref, Conversion.audio_size_bytes, Conversion.failure_code, and Conversion.expires_at in services/api/app/adapters/database.py
- [X] T015 Add private source and PodPost audio artifact persistence with deployment/job scoping for data-model.md `Conversion Artifact.conversion_id`, `Conversion Artifact.kind`, `Conversion Artifact.object_ref`, `Conversion Artifact.media_type`, `Conversion Artifact.size_bytes`, `Conversion Artifact.checksum`, and `Conversion Artifact.expires_at` in services/api/app/adapters/object_storage.py
- [X] T016 Implement RabbitMQ job publishing and versioned ConversionJob validation for contracts/conversion-job.schema.json in services/api/app/adapters/broker.py
- [X] T017 Implement the worker consumer and bounded idempotent attempt handling in services/worker/app/consumer/job_consumer.py
- [X] T018 Implement authenticated internal worker callback clients for progress, complete, and fail in services/api/app/api/internal_callbacks.py
- [X] T019 Implement conversion state transition guards for queued -> processing -> completed/failed -> expired in services/api/app/domain/conversion.py
- [X] T020 [P] Implement structured log redaction for credentials, provider details, filenames when unsafe, and Conversion.id bearer capabilities in services/api/app/adapters/logging.py and services/worker/app/logging.py
- [X] T021 Implement public and internal health/readiness behavior with closed failures for database, broker, object storage, and provider configuration in services/api/app/api/health.py

**Checkpoint**: API, worker, database, broker, object storage, configuration, logging, and readiness foundations are ready.

---

## Phase 3: User Story 1 - Convert a PDF with PodPost (Priority: P1) 🎯 MVP

**Goal**: Let a person upload a compatible PDF, follow live progress, and download only completed PodPost MP3 audio.

**Independent Test**: Upload a small text-based PDF through the browser and verify accessible live status, a reproducible completed MP3 download, and no download before completion.

### Implementation for User Story 1

- [X] T022 [P] [US1] Implement the upload page shell, provider disclosure, privacy link, file limit, and accessible selection controls in apps/web/src/features/upload/UploadPage.tsx
- [X] T023 [P] [US1] Implement PDF drag-and-drop and native file selection validation using react-dropzone in apps/web/src/features/upload/PdfDropzone.tsx
- [X] T024 [P] [US1] Implement conversion progress and completed download UI in apps/web/src/features/conversion/ConversionStatus.tsx
- [X] T025 [US1] Implement public configuration and conversion API client calls for GET /api/v1/config and POST /api/v1/conversions in apps/web/src/features/conversion/api.ts
- [X] T026 [US1] Implement SSE status subscription with reconnect and GET-status recovery within the SC-006 3-second browser update target in apps/web/src/features/conversion/useConversionEvents.ts
- [X] T027 [US1] Implement GET /api/v1/config and public provider disclosure from Deployment Configuration in services/api/app/api/public_config.py
- [X] T028 [US1] Implement multipart POST /api/v1/conversions with API-owned server-detected PDF validation, text compatibility checks, upload limits, and source artifact creation before enqueueing in services/api/app/api/conversions.py
- [X] T029 [US1] Add defense-in-depth PDF validation and text compatibility checks in the worker pipeline in services/worker/app/pipeline/pdf_validation.py
- [X] T030 [US1] Enforce Conversion.source_size_bytes as positive and no greater than Deployment Configuration.max_upload_bytes from data-model.md in services/api/app/application/create_conversion.py
- [X] T031 [US1] Implement PDF text extraction and bounded chunking in services/worker/app/pipeline/pdf_text.py
- [X] T032 [US1] Implement replaceable text-preparation provider and MP3 speech-synthesis provider adapters in services/worker/app/providers/text_provider.py and services/worker/app/providers/speech_provider.py
- [X] T033 [US1] Implement the conversion pipeline that publishes monotonic progress, uploads only a complete MP3 object, and never exposes partial audio in services/worker/app/pipeline/convert.py
- [X] T034 [US1] Implement GET /api/v1/conversions/{conversionId} and SSE GET /api/v1/conversions/{conversionId}/events with persisted updates that can meet the SC-006 95%-within-3-second target in services/api/app/api/conversions.py
- [X] T035 [US1] Implement GET /api/v1/conversions/{conversionId}/audio only for completed results with a private, temporary audio object in services/api/app/api/conversions.py
- [X] T036 [US1] Implement explicit source/audio cleanup and expiry transitions for Conversion and Conversion Artifact fields in data-model.md in services/api/app/adapters/retention.py
- [X] T037 [US1] Add request and concurrent-conversion enforcement using Deployment Configuration.max_requests and Deployment Configuration.max_concurrent_conversions from data-model.md in services/api/app/adapters/limits.py

**Checkpoint**: User Story 1 is independently usable end to end through upload, live status, completed MP3 download, and safe cleanup.

---

## Phase 4: User Story 2 - Deploy independent configured instances (Priority: P2)

**Goal**: Reproduce isolated instances with their own host, provider settings, credentials, infrastructure scope, and limits.

**Independent Test**: Install two Helm releases with different hostnames and models, send a PDF to each, and verify each conversion uses only that release's immutable configuration and isolated resources.

### Implementation for User Story 2

- [X] T038 [P] [US2] Create parameterized Helm chart metadata, values, and templates in deploy/helm/podpost/Chart.yaml, deploy/helm/podpost/values.yaml, and deploy/helm/podpost/templates/
- [X] T039 [P] [US2] Add data-model.md `Deployment Configuration.public_host`, `Deployment Configuration.privacy_policy_url`, `Deployment Configuration.provider_display_name`, `Deployment Configuration.text_provider`, `Deployment Configuration.speech_provider`, `Deployment Configuration.max_upload_bytes`, `Deployment Configuration.max_requests`, `Deployment Configuration.max_concurrent_conversions`, and `Deployment Configuration.artifact_retention_seconds` to deploy/helm/podpost/values.yaml
- [X] T040 [US2] Add Gateway API routes and hostname/TLS configuration for each release in deploy/helm/podpost/templates/gateway.yaml
- [X] T041 [US2] Add API, worker, and web Deployments with independently versioned images and resource settings in deploy/helm/podpost/templates/deployment.yaml
- [X] T042 [US2] Configure external Secret references for data-model.md `Deployment Configuration.provider_credentials`, `Deployment Configuration.database`, `Deployment Configuration.broker`, and `Deployment Configuration.object_storage` in deploy/helm/podpost/templates/secrets.yaml
- [X] T043 [US2] Add namespace and isolate PostgreSQL, RabbitMQ virtual host/queues, and object-storage scope for data-model.md `Deployment Configuration.database`, `Deployment Configuration.broker`, and `Deployment Configuration.object_storage` in deploy/helm/podpost/templates/dependencies.yaml
- [X] T044 [US2] Implement immutable-at-acceptance data-model.md `Conversion.config_version` snapshots and reject in-flight configuration changes in services/api/app/application/create_conversion.py and services/worker/app/config.py
- [X] T045 [US2] Validate public_host, provider, endpoint, credential, limit, database, broker, and object-storage readiness inputs in services/api/app/adapters/config.py
- [X] T046 [US2] Add deployment identity and isolated data scopes to RabbitMQ job publication and worker consumption in services/api/app/adapters/broker.py and services/worker/app/consumer/job_consumer.py
- [X] T047 [US2] Add Helm manifest validation, image/rollout configuration, and readiness gates in deploy/helm/podpost/templates/ and deploy/helm/podpost/values.schema.json

**Checkpoint**: Two independently addressable releases can serve conversions with isolated configuration and infrastructure.

---

## Phase 5: User Story 3 - Report conversion failures safely (Priority: P3)

**Goal**: Give clear actionable failures for incompatible PDFs and operational/provider outages without exposing secrets or partial results.

**Independent Test**: Submit corrupt, protected, no-text, oversize, and provider-outage scenarios and verify safe terminal failures, retry guidance, cleanup, and no partial download.

### Implementation for User Story 3

- [X] T048 [US3] Implement public Problem responses and allowlisted conversion failure codes in services/api/app/api/errors.py
- [X] T049 [US3] Implement corrupt, protected, empty, and no-extractable-text classification in services/worker/app/pipeline/pdf_validation.py
- [X] T050 [US3] Implement bounded provider retries and terminal FailureReport mapping to provider_unavailable, provider_rejected_request, synthesis_failed, or processing_timeout in services/worker/app/pipeline/convert.py
- [X] T051 [US3] Implement terminal failure callbacks and immediate source/partial-object cleanup in services/api/app/api/internal_callbacks.py and services/api/app/adapters/retention.py
- [X] T052 [US3] Prevent completed/failed/expired Conversion records from being restored by late callbacks in services/api/app/domain/conversion.py
- [X] T053 [US3] Redact raw provider errors and provider_credentials from API responses and worker/API logs in services/api/app/adapters/logging.py and services/worker/app/logging.py
- [X] T054 [US3] Add expired-state handling that prevents download and removes remaining artifacts according to Conversion.expires_at in services/api/app/adapters/retention.py
- [X] T055 [US3] Implement retryable 429 and unavailable 503 responses without infrastructure detail in services/api/app/api/errors.py

**Checkpoint**: Every tested failure is visible, safe, terminal where appropriate, and cleans up temporary content.

---

## Phase N: Polish & Cross-Cutting Concerns

**Purpose**: Complete documentation, release metadata, delivery automation, and end-to-end verification across stories.

- [X] T056 [P] Document local prerequisites, secret-safe configuration, start/stop, validation, and diagnosis in README.md
- [X] T057 [P] Document kind setup, image build/loading, Helm installation, readiness, and rollback in deploy/local/README.md
- [X] T058 [P] Add CI formatting, static analysis, Python and frontend test execution, OpenAPI/schema validation, container build, and Helm manifest linting in .github/workflows/ci.yml
- [X] T059 [P] Add pull-request overview generation containing change summary, affected areas, verification, and risks in .github/workflows/pr-overview.yml
- [X] T060 [P] Add version/release consistency checks for VERSION and CHANGELOG.md in .github/workflows/release.yml
- [X] T061 [P] Add safe release and promotion/readiness/rollback configuration in deploy/helm/podpost/templates/
- [X] T062 Add measurable acceptance verification in tests/e2e/ for SC-001: 95% of compatible 30-page PDFs complete within 10 minutes, and SC-006: 95% of available status/progress changes become visible in-browser within 3 seconds
- [X] T063 Validate public/internal API contracts and conversion-job.schema.json against contracts/openapi.yaml and contracts/conversion-job.schema.json
- [X] T064 Review the implementation against .specify/memory/constitution.md and record material compliance or explicit exceptions in specs/001-podpost/tasks.md
- [X] T065 [P] Add pytest API unit and integration coverage for upload validation, state transitions, cleanup, and redaction in services/api/tests/
- [X] T066 [P] Add pytest worker coverage for PDF compatibility, text extraction, provider failures, retries, and complete-only audio publication in services/worker/tests/
- [X] T067 [P] Add Vitest and React Testing Library coverage for accessible file selection, drag-and-drop, provider disclosure, and live status UI in apps/web/tests/
- [X] T068 [P] Add Playwright end-to-end coverage for successful MP3 download, invalid upload errors, provider outage, expiry, and two-deployment isolation in tests/e2e/
- [X] T069 [P] Add contract and boundary validation tests for OpenAPI public/internal APIs, conversion-job.schema.json, and Helm readiness configuration in services/api/tests/contract/

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Starts immediately and produces the repository structure and build configuration.
- **Foundational (Phase 2)**: Depends on Setup; blocks every user-story phase.
- **User Story 1 (Phase 3)**: Depends on Foundational only and is the MVP increment.
- **User Story 2 (Phase 4)**: Depends on Foundational; it can proceed in parallel with User Story 1 after Foundation is complete.
- **User Story 3 (Phase 5)**: Depends on Foundational and the shared failure/state infrastructure, but can proceed in parallel with deployment work once Foundation is complete.
- **Polish (Phase N)**: Starts after the desired user stories reach their checkpoints.

### User Story Dependencies

- **US1**: Independent after the API/worker/object/broker foundation.
- **US2**: Independent after configuration and isolation foundations; validates rather than reusing US1-specific UI behavior.
- **US3**: Independent after conversion state and callback foundations; exercises US1 pipeline boundaries.

### Within Each User Story

- Models and adapters precede public or internal service behavior.
- API and worker contracts precede orchestration integration.
- Core conversion behavior precedes cleanup and download integration.
- A story is complete only after its independent test criteria pass.

---

## Parallel Opportunities

- T002-T006 can initialize independent Python and frontend projects in parallel.
- T008-T011 can run container, local-cluster, contract, and documentation setup in parallel.
- T013, T020, and other [P] foundational tasks can proceed independently after the project structure exists.
- T022-T024 can implement independent frontend components in parallel.
- T027-T028 and T034-T035 can share contract definitions but should be split into implementation tasks rather than combined.
- T038-T043 can parallelize independent Helm chart sections.
- T056-T061 can parallelize documentation and CI/release work.
- Once Phase 2 completes, US1, US2, and US3 can be assigned to separate developers and implemented in parallel.

## Parallel Example: User Story 1

```text
T022 Upload page shell in apps/web/src/features/upload/UploadPage.tsx
T023 PDF dropzone in apps/web/src/features/upload/PdfDropzone.tsx
T024 Conversion status UI in apps/web/src/features/conversion/ConversionStatus.tsx
T031 PDF text extraction in services/worker/app/pipeline/pdf_text.py
T032 Provider adapters in services/worker/app/providers/
T034 Public status/SSE endpoints in services/api/app/api/conversions.py
```

## Parallel Example: User Story 2

```text
T038 Helm chart structure in deploy/helm/podpost/
T039 Deployment values in deploy/helm/podpost/values.yaml
T040 Gateway API route in deploy/helm/podpost/templates/gateway.yaml
T041 Application Deployments in deploy/helm/podpost/templates/deployment.yaml
T043 Infrastructure scope in deploy/helm/podpost/templates/dependencies.yaml
```

## Parallel Example: User Story 3

```text
T048 Public safe errors in services/api/app/api/errors.py
T049 PDF failure classification in services/worker/app/pipeline/pdf_validation.py
T053 Secret/error redaction in services/api/app/adapters/logging.py
T054 Expiry and cleanup in services/api/app/adapters/retention.py
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup.
2. Complete Phase 2: Foundational prerequisites.
3. Complete Phase 3: User Story 1.
4. Stop and validate the primary browser upload, live status, completed MP3 download, and cleanup flow.
5. Deploy/demo the MVP only after User Story 1 passes independently.

### Incremental Delivery

1. Establish Setup and Foundation.
2. Add and independently validate User Story 1.
3. Add and independently validate User Story 2 deployment isolation.
4. Add and independently validate User Story 3 safe failure handling.
5. Complete polish and release automation before production promotion.

## Completion Notes

- Constitution review: the implementation provides separate API, worker, and web
  containers; versioned cross-service contracts; fail-closed configuration;
  automated formatting, tests, security audit, container-build, and Helm checks;
  secret-safe local/deployment configuration; and readiness-gated Helm rollouts
  with a documented rollback procedure.
- Exception: automatic production promotion is not configured because no
  production Kubernetes target, identity, or approval policy was specified.
  The release workflow publishes verified images and the documented Helm
  release command supports `--atomic --wait`; add target-specific promotion
  only after those deployment details are chosen.
- Acceptance limitation: the opt-in SC-001/SC-006 benchmark is implemented but
  was not run against a live provider-backed deployment, so those production
  performance targets remain unmeasured.
- Runtime verification: all three service images built successfully, and the
  local kind deployment reached ready state with PostgreSQL, RabbitMQ, RustFS,
  API, worker, and web. Web, public configuration, and API readiness endpoints
  were smoke-tested. A provider-backed audio conversion was not run because no
  valid speech-provider credential was configured.

### Parallel Team Strategy

1. The team completes Setup and Foundational work together.
2. After Foundation, assign:
   - Developer A: User Story 1
   - Developer B: User Story 2
   - Developer C: User Story 3
3. Integrate only through the versioned API and job contracts, with each story validated against its independent checkpoint.

## Notes

- Tasks marked [P] use different files and do not depend on incomplete tasks in the same execution batch.
- [US1], [US2], and [US3] labels are limited to user-story phases.
- Setup, Foundational, and Polish tasks have no story labels.
- Every constrained field in data-model.md is associated by exact `Entity.field` citation with an implementing task.
- Commit after each task or logical task group.
- Stop at each checkpoint and verify the story independently before proceeding.
