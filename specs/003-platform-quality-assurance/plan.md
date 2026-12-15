# Implementation Plan: Platform Quality Assurance Foundation

**Branch**: `003-platform-quality-assurance` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-platform-quality-assurance/spec.md`

## Summary

Instrument the existing FastAPI API, asynchronous worker, all external dependency boundaries,
and end-to-end PDF-to-MP3 conversion lifecycle with Prometheus-compatible request, latency, and
failure metrics while preserving existing REST and RabbitMQ contracts. Add a Docker Compose
observability stack with Prometheus, Grafana dashboards and provisioned Grafana Alerting
resources for API, dependency, provider, and conversion failures, using environment-supplied
ntfy credentials. Establish isolated Python integration suites, runnable formatting/lint scripts,
historically accurate release architecture documentation, and v0.3.0 release gates.

The application remains deployed in the existing local Kubernetes workflow; Compose runs the
local observability tools alongside it.

## Technical Context

**Language/Version**: Python 3.12 for API and worker; TypeScript 5.7 / React 18 for web

**Primary Dependencies**: FastAPI 0.115+, HTTPX 0.28+, Pydantic Settings 2.x, pytest 8.x,
Ruff 0.8+, Prettier 3.x, Prometheus Python client (new runtime dependency for API and worker),
Prometheus and Grafana container images (new local development dependencies)

**Storage**: Existing PostgreSQL, RabbitMQ, and S3-compatible object storage; no schema changes

**Testing**: pytest with FastAPI TestClient and HTTPX MockTransport, parameterized API/worker
integration cases, fake PostgreSQL/RabbitMQ/object-storage boundaries or ephemeral services,
existing web Vitest/Playwright tests, Helm and Compose configuration checks

**Target Platform**: Linux containers; Kubernetes for the application; Docker Compose for the
local Prometheus/Grafana stack

**Project Type**: Microservice web application: React frontend, FastAPI API, asynchronous Python
worker

**Performance Goals**: No new latency target is specified. Instrumentation must add bounded
overhead and must not perform blocking network or disk work on request paths.

**Constraints**: Keep existing `contracts/openapi.yaml` and
`contracts/conversion-job.schema.json` behavior unchanged. Expose metrics only through the
internal API and worker services, not through the public Gateway or web proxy. Metric labels
must use bounded values and exclude identifiers, filenames, SQL, message bodies, object keys,
URLs, text, secrets, and raw exception messages. Instrument calls at owning adapter/operation
boundaries without blocking request paths. CI and the default integration command must not use
real provider credentials or external provider networks.

**Scale/Scope**: Instrument API HTTP requests, PostgreSQL, RabbitMQ, S3-compatible object
storage, OpenAI-compatible and Deepgram provider operations, optional OpenAI-compatible text
preparation, and conversion lifecycle outcomes. The API and worker each run as one process per
container today; scrape each replica separately instead of enabling Python multiprocess mode.

## Constitution Check

**Status: PASS**

- **Simplicity and ownership**: Reuse the existing API, worker health listener, HTTPX client,
  SQLAlchemy engine hooks, dependency adapters, pytest fixtures, Helm services, and
  Ruff/Prettier configuration. Do not add a service, shared runtime package, database schema, or
  provider abstraction solely for metrics.
- **API and service contracts**: Add `/metrics` as an internal operational endpoint, excluded
  from the public OpenAPI schema and not routed by Nginx or the public Gateway. Preserve current
  API response bodies, status codes, conversion-job messages, and worker callbacks.
- **Observability and alerting**: Provide counters, histograms, and bounded labels for every API
  route, the worker readiness endpoint, external integration, and conversion lifecycle;
  provision dashboards, API/dependency/provider/conversion alert rules, contact points,
  actionable thresholds, and runbooks.
- **Testing gate**: Separate integration-marked API and worker tests from the existing unit
  suite. Intercept provider HTTP traffic and use isolated fakes or ephemeral services for
  PostgreSQL, RabbitMQ, and object storage; never provide paid provider credentials to CI.
- **Documentation and formatting**: Document public Python and TypeScript interfaces, adapters,
  configuration schemas, and non-obvious behavior. Preserve historical v0.1.0/v0.2.0 overviews
  and finalize the v0.3.0 architecture overview. Add runnable fix scripts while keeping CI
  checks non-mutating.
- **Local operations**: Compose supplements the current kind/Kubernetes application workflow; it
  does not replace the required containerized Kubernetes workflow.
- **Security and reliability**: Keep metrics internal, redact sensitive data, bind local UI
  ports to loopback, and supply Grafana/ntfy secrets through ignored environment files.
- **Release readiness**: Align all release metadata to v0.3.0 at release time and require the
  tagged-release workflow to call the same CI/integration and metadata checks before image
  publication.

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
│   │   ├── observability.py           # API request and conversion metrics
│   │   ├── main.py                    # Internal /metrics route and request instrumentation
│   │   ├── api/internal_callbacks.py  # First-terminal conversion measurement
│   │   └── adapters/
│   │       ├── database.py            # PostgreSQL operation instrumentation
│   │       ├── broker.py              # RabbitMQ operation instrumentation
│   │       └── object_storage.py      # S3-compatible operation instrumentation
│   ├── tests/
│   │   └── integration/
│   │       ├── test_metrics_api.py    # Routing, request, and conversion metrics
│   │       └── test_dependency_metrics.py
│   └── pyproject.toml                 # Runtime dependency and pytest marker
└── worker/
    ├── app/
    │   ├── observability.py           # Worker integration metrics
    │   ├── consumer/job_consumer.py   # /metrics, readiness, and RabbitMQ observations
    │   ├── pipeline/convert.py        # Conversion processing and provider observations
    │   └── integrations.py            # Worker object-storage operation observations
    ├── tests/
    │   ├── integration/
    │   │   ├── test_provider_contract.py
    │   │   ├── test_dependency_metrics.py
    │   │   └── test_metrics_worker.py  # Readiness request metric assertions
    │   └── fixtures/providers/        # Sanitized offline response fixtures only
    └── pyproject.toml                 # Runtime dependency and pytest marker
apps/
└── web/src/features/conversion/api.ts # Public TypeScript contracts and TSDoc
deploy/
└── observability/
    ├── compose.yaml
    ├── prometheus/
    │   ├── prometheus.yml
    │   └── rules/
    ├── grafana/
    │   ├── provisioning/
    │   │   ├── datasources/
    │   │   ├── dashboards/
    │   │   └── alerting/
    │   └── dashboards/
    └── test/
        ├── metrics-simulator.py
        └── webhook-receiver.py
docs/
├── architecture/
│   ├── v0.1.0.md                     # Historical release baseline
│   ├── v0.2.0.md                     # Historical provider addition
│   ├── v0.3.0.md                     # Final as-built release overview
│   └── TEMPLATE.md
└── runbooks/
    └── integration-failure-alert.md
scripts/
├── observability-up.sh                # Local Kubernetes port-forwards + Compose startup
├── observability-down.sh
├── test-alert.sh                      # Test-profile alert simulation, no provider API
├── test-integration.sh                # Single API + worker integration command
├── format.sh                          # Ruff format and Prettier write
├── lint-fix.sh                        # Safe Ruff and ESLint automatic fixes
└── check-release-metadata.py          # Verify package/chart versions against VERSION
.github/workflows/
├── ci.yml                             # Unit, integration, lint, metadata, and build gates
└── release.yml                        # Reuses CI and verifies tag before publishing
README.md                              # Links to local observability and quality commands
```

**Structure Decision**: Keep runtime instrumentation inside its owning API and worker services.
Use SQLAlchemy engine events for bounded PostgreSQL call timing/outcomes; instrument broker,
object-storage, and provider operations at their owning adapter boundaries. Record conversion
duration and terminal outcome once, at the API's first terminal callback transition, with the API
owning the conversion metric family. Measure API routes and worker readiness requests at their
respective HTTP boundaries. Keep Compose,
Prometheus, Grafana provisioning, runbooks, release documentation, and test commands in their
`deploy`, `docs`, and `scripts` areas. Add integration tests under each service's existing pytest
root and mark them explicitly, so unit and integration CI gates can run independently.

Release validation treats the root `VERSION` as canonical and checks Python package metadata,
the web package/lockfile, Helm chart/app versions, all three Helm image tags (`v`-prefixed to
match published container tags), and the changelog heading in both CI and the tagged-release
workflow. For v0.3.0, update these values to 0.3.0 only after the feature gates pass. The release
workflow calls the reusable CI workflow and publishes only after all of its jobs, including the
offline integration and metadata checks, succeed.

## Complexity Tracking

No constitution violations. No extra production service or runtime abstraction is introduced.
