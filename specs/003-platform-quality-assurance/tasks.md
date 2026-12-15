# Tasks: Platform Quality Assurance Foundation

**Input**: Design documents from `/specs/003-platform-quality-assurance/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`, and
`quickstart.md`

**Organization**: Tasks are ordered by prerequisites and grouped by the user stories in
`spec.md`. The initial architecture and code documentation work is in setup as requested; the
release-topology update is completed after the observability and alerting design exists.

## Phase 1: Setup (Documentation Baseline)

**Purpose**: Establish the release documentation and document current public code before
instrumentation changes.

- [ ] T001 Document the existing v0.1.0 components, PDF-to-audio flow, OpenAI-compatible integration, and external dependencies in `docs/architecture/v0.1.0.md`
- [ ] T002 [P] Create the reusable release architecture outline, including required diagrams and observability/alerting sections, in `docs/architecture/TEMPLATE.md`
- [ ] T003 [P] Add PEP 257-compatible docstrings to public API routes, adapters, settings, and domain interfaces in `services/api/app/api/`, `services/api/app/adapters/`, and `services/api/app/domain/`
- [ ] T004 [P] Add PEP 257-compatible docstrings to worker settings, provider adapters, and non-obvious conversion interfaces in `services/worker/app/config.py`, `services/worker/app/providers/`, and `services/worker/app/pipeline/`

---

## Phase 2: Foundational (Runtime Metrics Dependency)

**Purpose**: Add the idiomatic Prometheus client before implementing either service's metrics.

- [ ] T005 Add the pinned `prometheus-client` runtime dependency to `services/api/pyproject.toml` and `services/worker/pyproject.toml`

**Checkpoint**: The Python services can import the Prometheus client; existing API and job
contracts remain unchanged.

---

## Phase 3: User Story 1 - Observe Application and Provider Health (Priority: P1) 🎯 MVP

**Goal**: Expose bounded Prometheus metrics for API requests and worker provider operations and
provide a local Prometheus/Grafana dashboard.

**Independent Test**: Run the application and observability stack, issue successful and failed
requests, and verify request counts, duration observations, provider failures, and dashboard
health without exposing metrics through the public Gateway or web proxy.

### Implementation for User Story 1

- [ ] T006 [P] [US1] Define API-local Prometheus registry, request counter, duration histogram, and bounded status/provider labels in `services/api/app/observability.py`
- [ ] T007 [US1] Expose internal `GET /metrics` and instrument completed non-metrics requests in `services/api/app/main.py`; exclude the route from the public OpenAPI schema and preserve existing response behavior
- [ ] T008 [P] [US1] Define worker-local provider request, duration, and failure metrics with bounded provider, operation, outcome, and status categories in `services/worker/app/observability.py` and instrument HTTPX provider operations in `services/worker/app/pipeline/convert.py`
- [ ] T009 [US1] Add Prometheus-format `GET /metrics` handling to the worker's existing internal HTTP listener in `services/worker/app/consumer/job_consumer.py`
- [ ] T010 [US1] Add pinned Prometheus and Grafana services with loopback-only UI ports and explicit credentials in `deploy/observability/compose.yaml`
- [ ] T011 [P] [US1] Configure Prometheus scrape targets for the API and worker port-forwards, scrape intervals, and rule-file discovery in `deploy/observability/prometheus/prometheus.yml`
- [ ] T012 [P] [US1] Provision the Prometheus datasource, dashboard provider, and dashboard panels for throughput, error rate, latency, and provider health in `deploy/observability/grafana/provisioning/datasources/prometheus.yaml`, `deploy/observability/grafana/provisioning/dashboards/provider.yaml`, and `deploy/observability/grafana/dashboards/podpost-overview.json`
- [ ] T013 [US1] Add observable-stack startup and shutdown scripts with loopback port-forwards to the kind API and worker services in `scripts/observability-up.sh` and `scripts/observability-down.sh`; document prerequisites and access in `deploy/local/README.md` and `README.md`

**Checkpoint**: `/metrics` works on both internal services, Prometheus scrapes them, and Grafana
loads its dashboard without manual provisioning.

---

## Phase 4: User Story 3 - Verify Application and Provider Wiring Without Paid Calls (Priority: P1)

**Goal**: Run isolated integration tests for real application wiring and the supported provider
adapters, including exact metric deltas.

**Independent Test**: Run `scripts/test-integration.sh`; verify API configuration/routing and
provider success, authentication, rate-limit, timeout, malformed-response, and server-error
scenarios pass using intercepted HTTP and synthetic fixtures only.

### Implementation for User Story 3

- [ ] T014 [US3] Configure the `integration` pytest marker and separate unit/integration selections in `services/api/pyproject.toml`, `services/worker/pyproject.toml`, and `.github/workflows/ci.yml`
- [ ] T015 [P] [US3] Add API integration tests for configuration loading, FastAPI routing/serialization, `/metrics` exposition, and request/failure counter deltas in `services/api/tests/integration/test_metrics_api.py`
- [ ] T016 [P] [US3] Add parameterized OpenAI-compatible and Deepgram provider contract tests using HTTPX interception and sanitized offline fixtures for success, 401, 429, timeout, malformed response, and 5xx cases in `services/worker/tests/integration/test_provider_contract.py` and `services/worker/tests/fixtures/providers/`
- [ ] T017 [US3] Add the single local integration command in `scripts/test-integration.sh` and a dedicated offline integration job in `.github/workflows/ci.yml`; ensure no real provider credentials are supplied

**Checkpoint**: The dedicated integration command tests real routing and provider request
construction while making no external provider calls.

---

## Phase 5: User Story 2 - Receive and Verify Actionable Failure Alerts (Priority: P2)

**Goal**: Provision actionable Grafana alerts routed to the configured ntfy.sh destination and
provide a safe simulated-failure verification path.

**Independent Test**: Cross a threshold using synthetic metrics, verify the rule transitions to
firing and reaches a local test receiver, then verify below-threshold and cooldown behavior
without calling a speech or text provider.

### Implementation for User Story 2

- [ ] T018 [P] [US2] Provision Grafana alert rules for the 10% failure rate with 20-request minimum or 5 provider failures in 5 minutes, with a 2-minute pending duration and 30-minute repeat interval, in `deploy/observability/grafana/provisioning/alerting/rules.yaml`
- [ ] T019 [P] [US2] Provision an ntfy.sh webhook contact point and notification policy with environment-supplied topic and protected authorization credentials in `deploy/observability/grafana/provisioning/alerting/contact-points.yaml`, `deploy/observability/grafana/provisioning/alerting/policies.yaml`, `deploy/observability/compose.yaml`, and safe placeholder variables in `.env.example`; use a local receiver override for alert tests
- [ ] T020 [P] [US2] Document alert symptoms, threshold meaning, diagnosis, mitigation, escalation, recovery, and cooldown in `docs/runbooks/provider-failure-alert.md`
- [ ] T021 [US2] Add a test-only synthetic metrics exporter and local webhook receiver under the explicit alert-test Compose profile in `deploy/observability/test/metrics-simulator.py`, `deploy/observability/test/webhook-receiver.py`, and `deploy/observability/compose.yaml`
- [ ] T022 [US2] Add `scripts/test-alert.sh` to start the alert-test profile, wait for the pending-to-firing transition, verify webhook delivery, and confirm test failures never use provider credentials or external provider networks

**Checkpoint**: The default alert policy and ntfy configuration are versioned, and simulated
failures can validate firing and delivery locally.

---

## Phase 6: User Story 4 - Maintain Release and Code Documentation Standards (Priority: P2)

**Goal**: Complete version-specific architecture documentation and contributor formatting and
lint workflows.

**Independent Test**: Review the architecture document and template against the implemented
topology, then run formatting and lint commands and confirm CI checks without rewriting files.

### Implementation for User Story 4

- [ ] T023 [US4] Update `docs/architecture/v0.1.0.md` and `docs/architecture/TEMPLATE.md` with the final metrics, Compose, Grafana alerting, ntfy, dependency, and data-flow topology; include Mermaid diagrams where they clarify flows
- [ ] T024 [US4] Document Python docstring and TypeScript TSDoc conventions and local quality commands in `README.md`; add `scripts/format.sh`, `scripts/lint-fix.sh`, and any required `apps/web/package.json` fix scripts while preserving non-mutating CI checks
- [ ] T025 [US4] Add or update the CI formatting and lint gates in `.github/workflows/ci.yml` for both Python services and the web app, without running fix-mode commands in CI

**Checkpoint**: Release documentation matches the deployed design, and contributor/CI quality
commands are documented and consistent.

---

## Phase 7: Polish & End-to-End Verification

**Purpose**: Validate the complete local stack and keep operational instructions executable.

- [ ] T026 Validate Compose and Prometheus configuration and run the complete integration command; correct any failures in `deploy/observability/compose.yaml`, `deploy/observability/prometheus/`, and `scripts/test-integration.sh`
- [ ] T027 Run the metrics and simulated-alert end-to-end scenarios from `specs/003-platform-quality-assurance/quickstart.md`; verify API/worker scrape health, dashboard signals, alert firing/delivery, and safe cooldown behavior, then update `README.md` and `deploy/local/README.md` with any required operational corrections

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies; architecture baseline, template, and code docstrings can
  be prepared in parallel.
- **Foundational (Phase 2)**: Depends on setup; Prometheus client dependency blocks service
  instrumentation.
- **User Story 1 (Phase 3)**: Depends on Phase 2; establishes the metric names and scrape targets
  used by all later work.
- **User Story 3 (Phase 4)**: Depends on User Story 1 metrics; tests assert the actual exposition
  and metric increments.
- **User Story 2 (Phase 5)**: Depends on User Story 1 and the Compose stack; alert rules consume
  the published metric families.
- **User Story 4 (Phase 6)**: Finalizes documentation and contributor gates after observability
  and alert paths are defined.
- **Polish (Phase 7)**: Depends on the desired stories; proves the full local integration and
  alert flow.

### User Story Dependencies

- **User Story 1 (P1)**: Depends on setup and the Prometheus client dependency.
- **User Story 3 (P1)**: Depends on User Story 1 metrics; API and provider tests can proceed in
  parallel after the integration marker is configured.
- **User Story 2 (P2)**: Depends on User Story 1 metric names and Compose provisioning; its
  rules, contact point, and runbook can be authored in parallel, then simulator and smoke test
  follow.
- **User Story 4 (P2)**: Initial architecture and docstring tasks are in setup; topology updates
  depend on User Stories 1 and 2, while formatting scripts depend only on existing tool configs.

### Parallel Opportunities

- **Setup**: T001–T004 work on separate documentation or service paths and can run in parallel.
- **Metrics**: API instrumentation (T006–T007) and worker instrumentation (T008–T009) can be
  developed independently after T005.
- **Observability configuration**: Prometheus configuration (T011) and Grafana dashboard
  provisioning (T012) can proceed independently after metric names are fixed.
- **Integration**: API integration tests (T015) and provider contract tests (T016) touch
  different service trees and can run in parallel after T014.
- **Alerting**: Alert rules (T018), contact-point routing (T019), and runbook (T020) touch
  separate files and can be authored in parallel.

---

## Parallel Example: User Story 1

```text
After T005:
Task: T006 API metric registry in services/api/app/observability.py
Task: T008 Worker provider metrics in services/worker/app/observability.py and pipeline

After metric names are agreed:
Task: T011 Prometheus scrape configuration
Task: T012 Grafana datasource and dashboard provisioning
```

## Implementation Strategy

### MVP First (User Story 1)

1. Complete documentation setup and the Prometheus dependency.
2. Implement API and worker metrics, internal exposition endpoints, and local Compose scraping.
3. Provision the dashboard and verify observed request/provider activity.
4. **Stop and validate** User Story 1 independently before adding alerting.

### Incremental Delivery

1. Deliver the metrics/dashboard slice.
2. Add the separate provider/API integration suite and CI command.
3. Add alert policy, ntfy routing, runbook, and simulated delivery checks.
4. Complete release architecture documentation, code-style scripts, and final quickstart run.

## Notes

- `[P]` tasks use separate files and have no dependency on another incomplete task.
- User-story labels map directly to `spec.md`; setup and polish tasks are shared prerequisites or
  cross-cutting verification.
- HTTPX test transports and fixtures must never fall back to live providers.
- The default application remains in kind/Kubernetes; only the observability stack runs in
  Docker Compose.
