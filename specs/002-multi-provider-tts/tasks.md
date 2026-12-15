# Tasks: Multi-Provider Speech Synthesis

**Input**: Design documents from `specs/002-multi-provider-tts/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/speech-provider.md`, `quickstart.md`

**Tests**: Automated tests are included because the project constitution requires verification for behavior changes.

**Organization**: Tasks are grouped by user story so each story can be verified independently.

## Format

`- [ ] T### [P?] [Story?] Description with file path`

All paths are relative to the repository root.

## Phase 1: Setup

**Purpose**: Reuse the existing Python services, React app, test runners, and Helm chart; no project initialization is needed.

## Phase 2: Foundational Configuration

**Purpose**: Allow both services and deployment values to represent the new provider before implementing user stories.

- [X] T001 [P] Add API settings tests for accepted providers, unknown providers, and the Deepgram/text-preparation conflict in `services/api/tests/test_config.py`
- [X] T002 [P] Add worker settings tests for accepted providers, unknown providers, missing provider credentials, and the Deepgram/text-preparation conflict in `services/worker/tests/test_config.py`
- [X] T003 [P] Validate API deployment settings against [data-model.md](data-model.md): `DeploymentSpeechConfiguration.speech_provider`, `DeploymentSpeechConfiguration.speech_model`, `DeploymentSpeechConfiguration.speech_endpoint`, `DeploymentSpeechConfiguration.provider_display_name`, `DeploymentSpeechConfiguration.text_provider`, and `DeploymentSpeechConfiguration.text_model` in `services/api/app/adapters/config.py`
- [X] T004 [P] Validate worker deployment settings against [data-model.md](data-model.md): `DeploymentSpeechConfiguration.speech_provider`, `DeploymentSpeechConfiguration.speech_model`, `DeploymentSpeechConfiguration.speech_voice`, `DeploymentSpeechConfiguration.speech_endpoint`, `DeploymentSpeechConfiguration.speech_provider_api_key`, `DeploymentSpeechConfiguration.text_provider`, `DeploymentSpeechConfiguration.text_model`, and `DeploymentSpeechConfiguration.config_version` in `services/worker/app/config.py`
- [X] T005 [P] Allow `deepgram` while retaining the OpenAI-compatible default in `deploy/helm/podpost/values.schema.json`, `deploy/helm/podpost/values.yaml`, and `deploy/local/values.yaml`; follow [data-model.md](data-model.md) for `DeploymentSpeechConfiguration.speech_provider`, `DeploymentSpeechConfiguration.speech_model`, `DeploymentSpeechConfiguration.speech_voice`, `DeploymentSpeechConfiguration.speech_endpoint`, `DeploymentSpeechConfiguration.speech_provider_api_key`, `DeploymentSpeechConfiguration.provider_display_name`, `DeploymentSpeechConfiguration.text_provider`, and `DeploymentSpeechConfiguration.text_model`

**Checkpoint**: API, worker, and Helm configuration accept only supported provider combinations.

## Phase 3: User Story 1 - Configure a Speech Provider (Priority: P1) - MVP

**Goal**: Configure Deepgram or the existing OpenAI-compatible provider per deployment and generate MP3 through the current PDF conversion flow.

**Independent Test**: With mocked provider HTTP responses, verify both providers complete a PDF conversion with an MP3 artifact and the OpenAI-compatible request, defaults, lifecycle, and artifact behavior remain unchanged.

### Tests for User Story 1

- [X] T006 [P] [US1] Add mocked OpenAI-compatible regression tests for existing defaults, endpoint, Bearer authorization, request payload, MP3 response, and HTTP failures; retain Deepgram tests for endpoint, model, `Token` authorization, text payload, MP3 response, and HTTP failures in `services/worker/tests/test_speech_provider.py`
- [X] T007 [P] [US1] Add successful conversion tests for both providers in `services/worker/tests/test_conversion_pipeline.py`, verifying the existing conversion lifecycle and artifact metadata remain unchanged

### Implementation for User Story 1

- [X] T008 [US1] Implement the Deepgram REST adapter using existing `httpx` in `services/worker/app/providers/deepgram.py`; use [data-model.md](data-model.md) fields `DeploymentSpeechConfiguration.speech_model`, `DeploymentSpeechConfiguration.speech_endpoint`, `DeploymentSpeechConfiguration.speech_provider_api_key`, and `GeneratedAudio.media_type`; Deepgram selects voice through `speech_model` and does not use `speech_voice`
- [X] T009 [US1] Dispatch `openai-compatible` and `deepgram` in `services/worker/app/providers/speech_provider.py` while preserving the existing OpenAI request; follow [data-model.md](data-model.md) `DeploymentSpeechConfiguration.speech_provider`

**Checkpoint**: Both configured providers generate MP3 through the existing conversion pipeline.

## Phase 4: User Story 2 - Use the Deployment Provider (Priority: P2)

**Goal**: Show the configured external provider before PDF upload and keep provider selection out of the user flow.

**Independent Test**: Configure the public provider label as Deepgram; confirm `/api/v1/config` and the upload page show that label without exposing credentials or offering a model selector.

### Tests for User Story 2

- [X] T010 [P] [US2] Extend public configuration tests to verify `DeploymentSpeechConfiguration.provider_display_name` appears in the provider list and the API's `provider_credentials_ref` is never exposed in `services/api/tests/test_config.py`
- [X] T011 [P] [US2] Extend the upload-page test to verify the configured provider is disclosed before PDF upload and no provider selector is shown in `apps/web/tests/upload.test.tsx`

**Checkpoint**: Users see the deployment's provider disclosure and cannot change the configured provider.

## Phase 5: User Story 3 - Receive Consistent Audio and Failures (Priority: P3)

**Goal**: Keep MP3 output and safe conversion failure behavior consistent across providers, without publishing partial audio.

**Independent Test**: Exercise Deepgram HTTP rejection, provider outage, timeout, empty response, and invalid media type; confirm common safe failure codes and no completed or partial artifact.

### Tests for User Story 3

- [X] T012 [P] [US3] Add worker pipeline tests for rejection, outage, timeout, and incomplete output from both providers; verify unchanged conversion lifecycle and no partial artifact, cite [data-model.md](data-model.md) for `Conversion.failure_code` and `GeneratedAudio.media_type`, and ensure provider details are absent from logs in `services/worker/tests/test_conversion_pipeline.py`
- [X] T013 [P] [US3] Extend API conversion tests to verify existing safe messages for `Conversion.failure_code` and absence of raw provider details in `services/api/tests/test_conversion_api.py`

### Implementation for User Story 3

- [X] T014 [US3] Reject empty or non-MP3 Deepgram responses in `services/worker/app/providers/deepgram.py` so the existing worker maps them to `Conversion.failure_code`; enforce `GeneratedAudio.media_type` from [data-model.md](data-model.md)

**Checkpoint**: Both providers use the same MP3 download contract and safe conversion failure codes.

## Phase 6: Polish and Release

**Purpose**: Document operations, record release metadata, and run the feature validation flow.

- [X] T015 [P] Document OpenAI-compatible and Deepgram deployment settings, provider disclosure, secret handling, and the Deepgram/text-preparation restriction in `README.md`, `run_local.md`, `deploy/local/README.md`, and `.env.example`
- [X] T016 [P] Record the 0.2.0 speech-provider addition in `CHANGELOG.md` and set `VERSION` to `0.2.0`
- [ ] T017 Run the focused checks and live-provider quickstart in `specs/002-multi-provider-tts/quickstart.md`; resolve failures before considering the feature ready

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No tasks; existing project structure is reused.
- **Foundational (Phase 2)**: Required before all user stories. Run T001 and T002 in parallel; then run T003, T004, and T005 in parallel.
- **User Stories (Phase 3+)**: US1 and US2 can proceed in parallel after Phase 2. US3 depends on US1's provider adapter.
- **Polish (Phase 6)**: T015 and T016 can run in parallel after the user stories; T017 depends on all prior work.

### User Story Dependencies

- **US1 (P1)**: Starts after Phase 2; no dependency on another story.
- **US2 (P2)**: Starts after Phase 2; uses the existing public configuration and upload-page disclosure.
- **US3 (P3)**: Starts after US1 so Deepgram failures can be exercised through the provider adapter.

### Parallel Opportunities

- T001 and T002 use separate service test files.
- After configuration tests, T003, T004, and T005 touch separate API, worker, and Helm files.
- T006 and T007 can be written in parallel because they use separate worker test files.
- US1 and US2 can be implemented in parallel after foundational configuration.
- T010 and T011 use separate API and web test files.
- T012 and T013 use separate worker and API test files.
- T015 and T016 update separate documentation and release-metadata files.

## Parallel Examples

### User Story 1

```text
Run T006 and T007 in parallel; implement T008 after the adapter tests, then T009 after T008.
```

### User Story 2

```text
Run T010 and T011 in parallel after Phase 2.
```

### User Story 3

```text
Run T012 and T013 in parallel after US1; implement T014 after the worker failure tests.
```

## Implementation Strategy

### MVP

Complete Phase 2 and US1. This delivers the deployment-level Deepgram choice and preserves the existing OpenAI-compatible conversion path.

### Incremental Delivery

1. Complete provider configuration and US1; validate mocked Deepgram synthesis and OpenAI compatibility.
2. Complete US2; validate provider disclosure and the no-selector user flow.
3. Complete US3; validate normalized failures and partial-artifact cleanup.
4. Update documentation and release metadata, then run `quickstart.md`.

## Notes

- Tests are included to meet the project constitution's behavior-verification requirement.
- [P] marks tasks that touch separate files and can proceed without incomplete dependencies.
- No database migration or public OpenAPI schema change is planned.
