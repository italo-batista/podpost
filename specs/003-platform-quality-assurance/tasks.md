# Tasks: Platform Quality Assurance Foundation for v0.3.0

**Input**: Design documents from `/specs/003-platform-quality-assurance/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`, and
`quickstart.md`

**Organization**: Tasks are ordered by prerequisites and grouped by the user stories in `spec.md`.
Historical v0.1.0 and v0.2.0 architecture overviews remain accurate; v0.3.0 documentation is
finalized after the new operational paths are implemented.

## Phase 1: Setup (Documentation Baseline)

**Purpose**: Establish accurate release documentation and document the public code surfaces
before instrumentation changes.

- [ ] T001 Review and correct the historical architecture overviews in `docs/architecture/v0.1.0.md` and `docs/architecture/v0.2.0.md` against the version snapshots without attributing later capabilities to either release
- [ ] T002 [P] Create `docs/architecture/TEMPLATE.md` with required component, data-flow, dependency, and observability/alerting sections for future releases
- [ ] T003 [P] Add PEP 257-compatible docstrings to public API routes, adapters, configuration schemas, settings, and non-obvious application/domain logic in `services/api/app/api/`, `services/api/app/adapters/`, `services/api/app/application/`, `services/api/app/domain/`, and `services/api/app/main.py`
- [ ] T004 [P] Add PEP 257-compatible docstrings to worker settings/configuration schemas, provider adapters, and non-obvious conversion interfaces in `services/worker/app/config.py`, `services/worker/app/providers/`, and `services/worker/app/pipeline/`
- [ ] T005 [P] Add TSDoc to applicable exported API client functions, public TypeScript interfaces, and configuration contracts in `apps/web/src/features/conversion/api.ts` and related exported modules

---

## Phase 2: Foundational (Runtime Metrics Dependency)

**Purpose**: Add the metrics client before implementing the API, dependency, provider, or
conversion measurements.

- [ ] T006 Add the pinned `prometheus-client` runtime dependency to `services/api/pyproject.toml` and `services/worker/pyproject.toml`

**Checkpoint**: Both Python services can import the Prometheus client; existing API and job
contracts remain unchanged.

---

## Phase 3: User Story 1 - Observe Application, Dependency, and Conversion Health (Priority: P1)

**Goal**: Expose bounded Prometheus metrics for every API route, external integration, and
end-to-end conversion, then provide a local dashboard.

**Independent Test**: Run the application and observability stack, generate successful and failed
API requests, worker readiness requests, PostgreSQL/RabbitMQ/object-storage/provider operations,
and conversions, then verify each applicable count, duration, and outcome on the internal metrics
endpoints and dashboard.

### Implementation for User Story 1

- [ ] T007 Define API request counters, duration histograms, 5xx failure counters, and the internal `/metrics` route in `services/api/app/observability.py` and `services/api/app/main.py`; implement `Service HTTP Request Measurement.service`, `Service HTTP Request Measurement.provider`, `Service HTTP Request Measurement.operation`, `Service HTTP Request Measurement.method`, `Service HTTP Request Measurement.status_class`, `Service HTTP Request Measurement.request count`, `Service HTTP Request Measurement.duration`, and `Service HTTP Request Measurement.failure count` as specified in `data-model.md`
- [ ] T008 Instrument SQLAlchemy execution success, duration, and failure outcomes in `services/api/app/adapters/database.py`; implement `External Integration Measurement.service`, `External Integration Measurement.integration`, `External Integration Measurement.provider`, `External Integration Measurement.operation`, `External Integration Measurement.outcome`, `External Integration Measurement.error_type`, `External Integration Measurement.status_class`, `External Integration Measurement.request count`, `External Integration Measurement.duration`, and `External Integration Measurement.failure count` from `data-model.md` without labeling SQL text
- [ ] T009 Instrument RabbitMQ publish/connection operations and S3-compatible put/read/head/delete operations in `services/api/app/adapters/broker.py` and `services/api/app/adapters/object_storage.py`, using the `External Integration Measurement` fields and bounded operation values defined in `data-model.md`
- [ ] T010 Instrument worker speech/text provider attempts and worker object-storage operations in `services/worker/app/providers/`, `services/worker/app/pipeline/convert.py`, and `services/worker/app/integrations.py`, using all `External Integration Measurement` fields from `data-model.md` and preserving attempt-level retry counts
- [ ] T011 Instrument RabbitMQ job receipt/processing outcomes in `services/worker/app/consumer/job_consumer.py` using `External Integration Measurement.service`, `External Integration Measurement.integration`, `External Integration Measurement.provider`, `External Integration Measurement.operation`, `External Integration Measurement.outcome`, `External Integration Measurement.error_type`, `External Integration Measurement.status_class`, `External Integration Measurement.request count`, `External Integration Measurement.duration`, and `External Integration Measurement.failure count` from `data-model.md`
- [ ] T012 Record the first terminal conversion outcome and end-to-end duration in `services/api/app/api/internal_callbacks.py`; implement `Conversion Workflow Measurement.service`, `Conversion Workflow Measurement.provider`, `Conversion Workflow Measurement.operation`, `Conversion Workflow Measurement.outcome`, `Conversion Workflow Measurement.error_type`, `Conversion Workflow Measurement.conversion count`, and `Conversion Workflow Measurement.duration` from `data-model.md` exactly once per conversion
- [ ] T013 Add Prometheus-format `GET /metrics` handling and bounded request count/duration/status instrumentation for the worker readiness endpoint in `services/worker/app/consumer/job_consumer.py`; implement `Service HTTP Request Measurement.service`, `Service HTTP Request Measurement.operation`, `Service HTTP Request Measurement.method`, `Service HTTP Request Measurement.status_class`, `Service HTTP Request Measurement.request count`, `Service HTTP Request Measurement.duration`, and `Service HTTP Request Measurement.failure count` from `data-model.md`, keeping both routes off public Nginx/Gateway paths
- [ ] T014 Add pinned Prometheus and Grafana services with loopback-only UI ports and environment-supplied Grafana credentials in `deploy/observability/compose.yaml`
- [ ] T015 Configure Prometheus scrape targets for the API and worker port-forwards, scrape intervals, and rule-file discovery in `deploy/observability/prometheus/prometheus.yml`
- [ ] T016 Provision the Prometheus datasource and dashboard panels for HTTP throughput/errors/latency, dependency/provider health, and conversion outcomes in `deploy/observability/grafana/provisioning/datasources/prometheus.yaml`, `deploy/observability/grafana/provisioning/dashboards/provider.yaml`, and `deploy/observability/grafana/dashboards/podpost-overview.json`
- [ ] T017 Add local observability startup/shutdown scripts with loopback port-forwards and document prerequisites/access in `scripts/observability-up.sh`, `scripts/observability-down.sh`, `deploy/local/README.md`, and `README.md`

**Checkpoint**: API and worker expose internal metrics for requests, external operations, and
conversion outcomes; Prometheus scrapes both services and Grafana loads its provisioned dashboard.

---

## Phase 4: User Story 3 - Verify Application and Integration Wiring Without Paid Calls (Priority: P1)

**Goal**: Run isolated integration tests for the real API, dependency, provider, and metric wiring.

**Independent Test**: Run `scripts/test-integration.sh`; verify API configuration/routing, worker
readiness requests, database/broker/storage fakes, provider success/failure scenarios, and exact
metric deltas with no external provider calls.

### Implementation for User Story 3

- [ ] T018 Configure the `integration` pytest marker and separate unit/integration selections in `services/api/pyproject.toml`, `services/worker/pyproject.toml`, and `.github/workflows/ci.yml`
- [ ] T019 Add API integration tests for configuration loading, FastAPI routing/serialization, conversion create/read/terminal-callback persistence against an isolated database, PostgreSQL instrumentation, broker/storage adapter outcomes, and request/dependency/conversion metric deltas in `services/api/tests/integration/test_metrics_api.py` and `services/api/tests/integration/test_dependency_metrics.py`
- [ ] T020 Add worker readiness success/failure request-metric assertions, parameterized OpenAI-compatible and Deepgram provider contract tests, and RabbitMQ/object-storage success/failure metric tests using HTTPX interception and sanitized offline fixtures in `services/worker/tests/integration/test_metrics_worker.py`, `services/worker/tests/integration/test_provider_contract.py`, `services/worker/tests/integration/test_dependency_metrics.py`, and `services/worker/tests/fixtures/providers/`
- [ ] T021 Add the single local integration command and a dedicated offline integration job in `.github/workflows/ci.yml`; implement `scripts/test-integration.sh` so it supplies no real provider credentials and cannot reach paid provider endpoints

**Checkpoint**: The dedicated command tests actual application wiring and every supported provider
contract without paid provider calls.

---

## Phase 5: User Story 2 - Receive and Verify Actionable Failure Alerts (Priority: P2)

**Goal**: Alert on API, external dependency, provider, and conversion failures through ntfy.sh and
verify threshold, suppression, delivery, and cooldown behavior safely.

**Independent Test**: Emit synthetic API/dependency/provider/conversion signals, verify a
threshold-crossing notification reaches a local receiver, and confirm below-threshold and cooldown
scenarios do not send extra notifications.

### Implementation for User Story 2

- [ ] T022 Provision Grafana rules for API 5xx, external integration/provider operation failures, and conversion failures in `deploy/observability/grafana/provisioning/alerting/rules.yaml`; implement `Alert Policy.signal_scope`, `Alert Policy.rate threshold`, `Alert Policy.minimum traffic`, `Alert Policy.absolute failure threshold`, `Alert Policy.trigger condition`, `Alert Policy.evaluation window`, `Alert Policy.pending duration`, and `Alert Policy.repeat interval` from `data-model.md`
- [ ] T023 Provision an ntfy.sh webhook contact point and notification policy with environment-supplied topic and protected authorization credentials in `deploy/observability/grafana/provisioning/alerting/contact-points.yaml`, `deploy/observability/grafana/provisioning/alerting/policies.yaml`, `deploy/observability/compose.yaml`, and safe placeholder variables in `.env.example`; implement `Alert Policy.destination` and `Alert Policy.credentials` from `data-model.md`
- [ ] T024 Document symptoms, diagnosis, mitigation, escalation, recovery, and anti-noise behavior for API, PostgreSQL, RabbitMQ, object-storage, provider, and terminal conversion failures in `docs/runbooks/integration-failure-alert.md`
- [ ] T025 Add a test-only synthetic exporter and local webhook receiver under the alert-test Compose profile in `deploy/observability/test/metrics-simulator.py`, `deploy/observability/test/webhook-receiver.py`, and `deploy/observability/compose.yaml`
- [ ] T026 Add `scripts/test-alert.sh` to verify below-threshold suppression, each threshold-crossing alert path, the pending-to-firing transition, webhook delivery, and cooldown without provider credentials or external provider networks

**Checkpoint**: Versioned alerts cover API and critical dependency/provider/conversion failures,
and their delivery/anti-noise behavior is locally testable.

---

## Phase 6: User Story 4 - Maintain Release and Code Documentation Standards (Priority: P2)

**Goal**: Finalize the v0.3.0 architecture overview, contributor quality scripts, and release gates.

**Independent Test**: Confirm v0.1.0/v0.2.0 overviews remain historically accurate, v0.3.0
documentation matches the implemented topology, style commands work, and publication is blocked
by failed CI or metadata checks.

### Implementation for User Story 4

- [ ] T027 Finalize `docs/architecture/v0.3.0.md` as an as-built overview of components, data flows, external dependencies, metrics, and alerting; preserve `docs/architecture/v0.1.0.md` and `docs/architecture/v0.2.0.md` as release-accurate history and use `docs/architecture/TEMPLATE.md` for the required structure
- [ ] T028 Document Python docstring and TypeScript TSDoc conventions and local quality commands in `README.md`; add `scripts/format.sh`, `scripts/lint-fix.sh`, and any required `apps/web/package.json` fix scripts while preserving non-mutating CI checks
- [ ] T029 Add or update CI formatting and lint gates for both Python services and the web app in `.github/workflows/ci.yml`, without running fix-mode commands in CI
- [ ] T030 Ensure `.github/workflows/release.yml` calls the reusable `.github/workflows/ci.yml` workflow and makes all image-publishing jobs depend on successful CI/integration and release-metadata checks before login or push
- [ ] T031 At v0.3.0 release preparation, align `VERSION`, `CHANGELOG.md`, `services/api/pyproject.toml`, `services/worker/pyproject.toml`, `apps/web/package.json`, `apps/web/package-lock.json`, and `deploy/helm/podpost/Chart.yaml`/`values.yaml`; run `scripts/check-release-metadata.py` and verify tag/image versions

**Checkpoint**: Historical documentation is unchanged in meaning, the v0.3.0 overview matches the
release implementation, and publishing is gated on CI and metadata verification.

---

## Phase 7: Polish & End-to-End Verification

**Purpose**: Validate the complete local stack and keep operational instructions executable.

- [ ] T032 Validate Compose, Prometheus, and Grafana provisioning; run `scripts/test-integration.sh` and `scripts/test-alert.sh`, correcting failures in `deploy/observability/`, `scripts/`, and service integration tests
- [ ] T033 Run the end-to-end scenarios from `specs/003-platform-quality-assurance/quickstart.md`; verify API/dependency/provider scrape health, conversion metrics, dashboard signals, alert firing/delivery, below-threshold suppression, cooldown, and release-gate behavior, then update `README.md`, `deploy/local/README.md`, and `docs/architecture/v0.3.0.md` with verified results

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Historical docs, template, and code documentation can proceed in parallel.
- **Foundational (Phase 2)**: Depends on setup; the Prometheus client blocks runtime instrumentation.
- **User Story 1 (Phase 3)**: Depends on the metrics dependency; establishes names and exposition
  used by tests, dashboards, and alert rules.
- **User Story 3 (Phase 4)**: Depends on User Story 1 metric contracts and registry behavior.
- **User Story 2 (Phase 5)**: Depends on User Story 1 metrics and Compose provisioning.
- **User Story 4 (Phase 6)**: Finalizes release documentation and contributor/release gates after
  operational behavior is defined.
- **Polish (Phase 7)**: Depends on the desired stories; proves the full local integration and
  alert flow.

### User Story Dependencies

- **User Story 1 (P1)**: Depends on setup and the Prometheus client dependency.
- **User Story 3 (P1)**: Depends on User Story 1 metric families; API and worker tests can then
  proceed in parallel.
- **User Story 2 (P2)**: Depends on User Story 1 metrics; rules, contact point, and runbook can
  proceed in parallel, followed by simulator and smoke test.
- **User Story 4 (P2)**: Initial code documentation is setup; final architecture depends on
  observability/alerting; formatting and release gates depend on existing tool configuration.

### Parallel Opportunities

- **Setup**: T002-T005 touch separate documentation/service paths and can proceed in parallel.
- **Metrics**: API request/database instrumentation (T007-T008) and worker provider metrics (T010)
  can proceed independently after T006 and metric names are fixed.
- **Integration**: API integration tests (T019) and worker provider/dependency tests (T020) touch
  separate service trees and can run in parallel after T018.
- **Alerting**: Alert rules (T022), contact-point routing (T023), and runbook (T024) touch
  separate files and can be authored in parallel after metric semantics are fixed.

## Implementation Strategy

### MVP First (User Story 1)

1. Complete documentation setup and the Prometheus dependency.
2. Implement API, database, broker, storage, provider, and conversion measurements.
3. Expose internal metrics, configure local scraping, and provision the dashboard.
4. Validate User Story 1 independently; do not treat the feature as release-complete until the
   integration, alerting, documentation, and release gates also pass.

### Incremental Delivery

1. Deliver the metrics/dependency dashboard slice.
2. Add isolated integration suites and the single CI command.
3. Add API/dependency/provider/conversion alert policies, ntfy routing, runbooks, and simulation.
4. Finalize v0.3.0 documentation, style automation, release metadata, and the tagged-release gate.

## Notes

- `[P]` tasks use separate files and have no dependency on another incomplete task.
- User-story labels map directly to `spec.md`; setup and polish tasks are shared prerequisites or
  cross-cutting verification.
- HTTPX test transports and dependency fakes must never fall back to live providers.
- The default application remains in kind/Kubernetes; only the observability stack runs in Docker
  Compose.
