# Implementation Plan: Platform Quality Assurance Foundation

**Branch**: `003-platform-quality-assurance` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-platform-quality-assurance/spec.md`

## Summary

Instrument the existing FastAPI API and asynchronous worker with Prometheus-compatible request,
latency, and failure metrics while preserving the existing REST and RabbitMQ contracts. Add a
Docker Compose observability stack with Prometheus, Grafana dashboards and provisioned Grafana
Alerting resources, using environment-supplied ntfy credentials. Establish isolated Python
integration suites, runnable formatting/lint scripts, and release architecture documentation.

The application remains deployed in the existing local Kubernetes workflow; Compose runs the
local observability tools alongside it.

## Technical Context

**Language/Version**: Python 3.12 for API and worker; TypeScript 5.7 / React 18 for web

**Primary Dependencies**: FastAPI 0.115+, HTTPX 0.28+, Pydantic Settings 2.x, pytest 8.x,
Ruff 0.8+, Prettier 3.x, Prometheus Python client (new runtime dependency for API and worker),
Prometheus and Grafana container images (new local development dependencies)

**Storage**: Existing PostgreSQL, RabbitMQ, and S3-compatible object storage; no schema changes

**Testing**: pytest with FastAPI TestClient and HTTPX MockTransport, parameterized API/worker
integration cases, existing web Vitest/Playwright tests, Helm and Compose configuration checks

**Target Platform**: Linux containers; Kubernetes for the application; Docker Compose for the
local Prometheus/Grafana stack

**Project Type**: Microservice web application: React frontend, FastAPI API, asynchronous Python
worker

**Performance Goals**: No new latency target is specified. Instrumentation must add bounded
overhead and must not perform blocking network or disk work on request paths.

**Constraints**: Keep existing `contracts/openapi.yaml` and
`contracts/conversion-job.schema.json` behavior unchanged. Expose metrics only through the
internal API and worker services, not through the public Gateway or web proxy. Metric labels
must use bounded values and exclude identifiers, filenames, URLs, text, secrets, and raw
exception messages. CI and the default integration command must not use real provider
credentials or external provider networks.

**Scale/Scope**: Instrument API HTTP requests and worker provider operations for the existing
OpenAI-compatible and Deepgram providers, plus optional OpenAI-compatible text preparation.
The API and worker each run as one process per container today; scrape each replica separately
instead of enabling Python multiprocess mode.

## Constitution Check

**Status: PASS**

- **Simplicity and ownership**: Reuse the existing API, worker health listener, HTTPX client,
  pytest fixtures, Helm services, and Ruff/Prettier configuration. Do not add a service, shared
  runtime package, database schema, or provider abstraction solely for metrics.
- **API and service contracts**: Add `/metrics` as an internal operational endpoint, excluded
  from the public OpenAPI schema and not routed by Nginx or the public Gateway. Preserve current
  API response bodies, status codes, conversion-job messages, and worker callbacks.
- **Observability and alerting**: Provide counters, histograms, bounded labels, provisioned
  dashboards/rules/contact points, actionable thresholds, and a runbook.
- **Testing gate**: Separate integration-marked API and worker tests from the existing unit
  suite. Intercept provider HTTP traffic and use fakes for database-adjacent infrastructure;
  never provide paid provider credentials to CI.
- **Documentation and formatting**: Document public interfaces, adapters, settings, and
  non-obvious behavior. Add runnable fix scripts while keeping CI checks non-mutating.
- **Local operations**: Compose supplements the current kind/Kubernetes application workflow; it
  does not replace the required containerized Kubernetes workflow.
- **Security and reliability**: Keep metrics internal, redact sensitive data, bind local UI
  ports to loopback, and supply Grafana/ntfy secrets through ignored environment files.

No constitution exceptions or additional complexity are required.

## Project Structure

### Documentation (this feature)

```text
specs/003-platform-quality-assurance/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/
    ├── metrics.md
    └── alerting.md
```

### Source Code (repository root)

```text
services/
├── api/
│   ├── app/
│   │   ├── observability.py           # API metrics registry and instrumentation
│   │   └── main.py                    # Internal /metrics route and request instrumentation
│   ├── tests/
│   │   └── integration/
│   │       └── test_metrics_api.py    # Request and exposition contract checks
│   └── pyproject.toml                 # Runtime dependency and pytest marker
└── worker/
    ├── app/
    │   ├── observability.py           # Provider metrics registry and bounded outcome mapping
    │   ├── consumer/job_consumer.py   # /metrics on existing internal health listener
    │   └── pipeline/convert.py        # Provider operation observations
    ├── tests/
    │   ├── integration/
    │   │   └── test_provider_contract.py
    │   └── fixtures/providers/        # Sanitized offline response fixtures only
    └── pyproject.toml                 # Runtime dependency and pytest marker
deploy/
└── observability/
    ├── compose.yaml
    ├── prometheus/
    │   ├── prometheus.yml
    │   └── rules/
    └── grafana/
        ├── provisioning/
        │   ├── datasources/
        │   ├── dashboards/
        │   └── alerting/
        └── dashboards/
scripts/
├── observability-up.sh                # Local Kubernetes port-forwards + Compose startup
├── observability-down.sh
├── test-alert.sh                      # Test-profile alert simulation, no provider API
├── test-integration.sh                # Single API + worker integration command
├── format.sh                          # Ruff format and Prettier write
├── lint-fix.sh                        # Safe Ruff and ESLint automatic fixes
└── check-release-metadata.py          # Verify package/chart versions against VERSION
docs/
└── architecture/
    ├── v0.1.0.md
    └── TEMPLATE.md                    # Reusable outline for v0.2.0 and later
.github/workflows/ci.yml               # Dedicated integration job and offline checks
README.md                              # Links to local observability and quality commands
```

**Structure Decision**: Keep runtime instrumentation inside its owning API and worker
services. Keep Compose, Prometheus, Grafana provisioning, release documentation, and test
commands in their corresponding existing `deploy`, `docs`, and `scripts` areas. Add integration
tests under each service's existing pytest root and mark them explicitly, so unit and integration
CI gates can run independently without moving current tests.

Release validation treats the root `VERSION` as canonical and checks Python package metadata,
the web package/lockfile, Helm chart/app versions, all three Helm image tags (`v`-prefixed to
match published container tags), and the changelog heading in both CI and the tagged-release
workflow.

## Complexity Tracking

No constitution violations. No extra production service or runtime abstraction is introduced.
