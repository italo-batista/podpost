# Implementation Plan: Multi-Provider Speech Synthesis

**Branch**: `002-multi-provider-transcription` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: User direction: "mantenha consistência com a atual stack do projeto, use padrões de simplicidade e modularização nas novas alterações"

## Summary

Add Deepgram as a deployment-selected text-to-speech provider alongside the existing OpenAI-compatible provider. Keep provider calls inside the existing Python worker, reuse its `httpx` client, map both providers to the current MP3 conversion result and safe failure codes, and preserve the public API and OpenAI defaults. Extend the existing settings validation, Helm configuration, and provider disclosure; add no service, SDK dependency, database migration, or user-facing provider selector.

## Technical Context

**Language/Version**: Python 3.12 for API and worker; React 18 and TypeScript 5.7 for web  
**Primary Dependencies**: FastAPI, Pydantic Settings, `httpx`, React, MUI, Helm; no new runtime dependency planned  
**Storage**: Existing PostgreSQL conversion metadata and private S3-compatible temporary PDF/MP3 objects; no schema change  
**Testing**: `pytest`/`pytest-asyncio`, mocked `httpx` provider requests, OpenAPI validation, Helm lint, Vitest and existing Playwright acceptance flow  
**Target Platform**: Docker images deployed to Kubernetes with the existing Helm chart  
**Project Type**: React web application with independently deployable FastAPI API and Python conversion worker  
**Performance Goals**: Preserve the worker's 120-second provider request timeout, 10-second connect timeout, bounded configured retries, and existing progress reporting; no new latency target is specified  
**Constraints**: Provider selection is deployment-only. Both providers must return MP3 through the current conversion contract. Deepgram uses a different REST path, request shape, and `Token` authorization scheme from the existing OpenAI-compatible endpoint. The optional text-preparation step currently shares the speech endpoint and credential; reject that combination when Deepgram is selected rather than add a second provider configuration in this release. Keep provider credentials in Kubernetes Secrets and expose only the configured public provider label.  
**Scale/Scope**: One additional TTS provider in release 0.2.0. Changes stay within the worker, API configuration validation, existing Helm values, public provider disclosure, documentation, and focused tests. No new service, database entity, or public API route.

## Constitution Check

| Principle | Gate |
|---|---|
| Solve the Real Problem Simply | PASS — one provider adapter and existing HTTP client; no SDK, service, or generalized plugin framework |
| Microservices with Clear Ownership | PASS — the worker owns provider calls; the API keeps deployment validation and public configuration |
| Correctness and Documentation | PASS — document provider configuration, external request shape, and unchanged public conversion contract |
| Design for Change | PASS — isolate provider-specific request/auth behavior behind the worker's existing synthesis boundary |
| Verifiable Behavior | PASS — add provider, configuration, failure, and OpenAI regression tests |
| Security and Privacy | PASS — keep keys in existing Secrets, do not return raw provider errors, disclose the configured public provider before upload |
| Reliability and Operability | PASS — preserve bounded retries/timeouts, common failure codes, and no partial audio publication |
| Optimize with Evidence | PASS — retain current timeout/retry behavior; introduce no speculative performance target |
| Reproducible Development | PASS — update local setup and provider configuration guidance |
| Containers and Kubernetes | PASS — extend existing Helm values/schema and environment configuration |
| Delivery Readiness | PASS — include relevant test, chart, and contract checks; record release notes |
| Release Metadata | PASS — implementation updates `VERSION` and `CHANGELOG.md` for the intended 0.2.0 release |
| Small Reviewable Steps | PASS — one provider addition with focused tests and no persistence migration |

No constitution violations or exceptions are required.

## Project Structure

### Documentation (this feature)

```text
specs/002-multi-provider-tts/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── speech-provider.md
└── checklists/
    └── requirements.md
```

### Source Code (repository root)

```text
apps/web/src/features/
└── upload/UploadPage.tsx                 # Reuse existing provider disclosure

services/api/app/
└── adapters/config.py                    # Accept and validate Deepgram selection

services/worker/app/
├── config.py                              # Validate provider and incompatible options
├── pipeline/convert.py                    # Keep provider-neutral conversion flow
└── providers/
    ├── speech_provider.py                 # Dispatch supported provider
    └── deepgram.py                        # New Deepgram TTS request adapter

services/api/tests/
└── test_config.py                         # Deployment and public disclosure checks

services/worker/tests/
├── test_config.py                         # Provider configuration and combination checks
├── test_conversion_pipeline.py            # Provider failures and output regression
└── test_speech_provider.py                 # Provider request/response contract tests

contracts/openapi.yaml                     # Existing public API; no schema change expected
deploy/helm/podpost/
├── values.yaml
├── values.schema.json
└── templates/configmap.yaml               # Deployment provider configuration
deploy/local/values.yaml
README.md
run_local.md
deploy/local/README.md
.env.example
CHANGELOG.md
VERSION
```

**Structure Decision**: Keep the current web/API/worker boundaries. Route provider-specific synthesis through a small worker adapter using the existing `httpx` client. Reuse the current public `/api/v1/config` disclosure, conversion API, MP3 storage, and failure codes. Do not add a service, shared private package, persistence model, public endpoint, or third-party SDK.
