# Research: Platform Quality Assurance Foundation

## Repository Findings

- The API is Python 3.12 / FastAPI. `services/api/app/main.py` owns lifespan and middleware;
  `services/api/app/api/conversions.py` implements the public REST flow and internal worker
  callbacks. The current public OpenAPI contract is `contracts/openapi.yaml`.
- The worker is Python 3.12 and consumes RabbitMQ jobs. Its configurable speech providers are
  `openai-compatible` and `deepgram`; optional text preparation also uses an OpenAI-compatible
  endpoint. These are HTTPX adapters, not an audio-transcription service. The actual flow is PDF
  text extraction, optional text preparation, and speech synthesis to MP3.
- The worker already exposes `/health/ready` on port 8001 through a small asyncio HTTP listener.
  The API service listens on port 8000. Kubernetes Services expose both internally. Nginx
  proxies `/api/` and `/health/`, but does not proxy arbitrary paths; the Gateway targets only
  the web service.
- The local application runs in kind/Kubernetes. Existing local setup uses `scripts/start-local.sh`
  and `kubectl port-forward`; `deploy/local/README.md` documents the workflow.
- API and worker tests already use `pytest`, `httpx.MockTransport`, and fake dependencies.
  `services/worker/tests/test_conversion_pipeline.py` demonstrates injecting an HTTPX mock
  transport into the real conversion path.
- CI already runs Ruff formatting/lint checks, pytest, frontend Prettier/ESLint, builds the
  service images, validates Helm, and runs browser tests. Python unit and integration tests
  currently share each service's `tests` root and are run together.
- At initial inspection the root `VERSION` and changelog declared `0.2.0`, while Python package
  metadata, web package metadata, Helm chart metadata, and default image tags still declared
  `0.1.0`. The release workflow only checked the root version and changelog, and it publishes
  images with `v`-prefixed tags. That discrepancy was resolved by making root `VERSION`
  canonical, aligning deployable package/chart metadata to `0.2.0`, aligning Helm image tags to
  `v0.2.0`, and adding a shared validator to CI and tagged releases. The OpenAPI document's
  `1.0.0` is an API contract version and remains independently versioned. The current feature
  targets the next release, v0.3.0.

## Decisions

### Prometheus Instrumentation

**Decision**: Use the official `prometheus-client` package in both Python services. Define
service-local registries, counters, and histograms; instrument API request completion in
FastAPI middleware, SQL statements using SQLAlchemy engine events, and broker/object-storage/
provider operations at their owning adapter boundaries. Instrument accepted conversion
lifecycles at the first terminal API callback, using the persisted creation timestamp for
end-to-end duration. Serve API metrics at an internal `/metrics` route and add `/metrics`
handling to the worker's existing port-8001 health listener.

**Rationale**: This is the idiomatic Python Prometheus client, works with the existing async
services, and supports bounded service/integration/provider/operation/error labels that generic
HTTP instrumentation does not supply. SQLAlchemy events cover ORM calls made throughout the API
without duplicating instrumentation at each route. Adapter-boundary timing captures broker and
object-storage calls where the application owns them. Emitting conversion measurements only on
the first terminal transition prevents duplicate callbacks from inflating results. The
instrumentation requires no change to the API's existing route contracts or worker job schema.

**Alternatives considered**:

- A FastAPI auto-instrumentation package: rejected as the only solution because it would not
  measure the worker's provider calls or define PodPost's stable provider/error categories.
- A new metrics sidecar or shared runtime package: rejected as unnecessary for two independent
  Python services with distinct metric ownership.
- Python client multiprocess mode: rejected for the current one-process-per-container API and
  worker. Each pod is a separate Prometheus target; multiprocess mode adds registry and cleanup
  constraints without current benefit.

### Metric Semantics and Privacy

**Decision**: Use request counters and duration histograms for API HTTP requests and all external
integration calls, plus failure counters and a conversion lifecycle counter/duration histogram.
Label only stable dimensions: service, integration, configured provider, operation, method/route
template where applicable, bounded status/outcome category, and bounded error type. Do not label
by raw URL, SQL, message contents, object keys, conversion ID, user data, exception text,
filename, or provider response.

**Rationale**: Prometheus counters model monotonic totals and histograms model distributions.
Static label vocabularies prevent unbounded time-series growth and avoid leaking request data.
Exclude `/metrics` itself from request accounting so scraping does not inflate application
traffic.

**Alternatives considered**:

- Using raw path parameters or exception messages as labels: rejected for high cardinality and
  privacy risk.
- Counting only API HTTP status: rejected because queued provider, database, broker, and storage
  failures occur at distinct boundaries and must be observable independently.

### Local Observability Stack and Alerting

**Decision**: Add a separate Docker Compose stack containing pinned Prometheus and Grafana
images. Use Grafana Unified Alerting with file-provisioned datasource, dashboard, alert rules,
contact point, and notification policy. Send notifications to the previously selected ntfy.sh
webhook using environment-expanded protected authorization credentials; do not add a separate
Alertmanager service.

Use explicit host-side port-forwards from the kind API and worker Services to loopback ports,
then scrape those targets from Compose using `host.docker.internal` on Docker Desktop and a
host-gateway mapping on Linux. Keep metrics off the Nginx and public Gateway routes. Bind the
Grafana and Prometheus host ports to loopback.

**Rationale**: The user explicitly requested Compose, while the existing app must remain on
Kubernetes. Grafana supports provisioning dashboards, datasources, and alerting resources from
version-controlled files and supports environment-variable expansion in provisioning
configuration. Built-in Grafana Alerting avoids another container and provides repeat intervals.
Docker Desktop provides a host alias for container-to-host access; the port-forward bridge keeps
Prometheus outside the kind network without publishing metrics publicly.

Alert defaults are the clarified combined rule generalized to all critical signals: an API or
integration failure rate above 10% with at least 20 operations in 5 minutes, or at least 5
failures for one integration/provider operation in 5 minutes; require 2 minutes pending and
repeat no more frequently than every 30 minutes. Apply the same absolute threshold to terminal
conversion failures. Use configurable provisioned rule values and runbooks for API, dependency,
and provider symptoms.

**Alternatives considered**:

- Deploying monitoring into kind: rejected because the latest user request explicitly requires
  Docker Compose for Prometheus and Grafana.
- Replacing the application's Kubernetes workflow with Compose: rejected; the app's documented
  local runtime remains kind/Kubernetes.
- A separate Alertmanager: not selected because Grafana Alerting can own provisioned rules and
  contact points with fewer moving components.
- Hardcoded notification tokens or credentials embedded in webhook URLs: rejected. Grafana's
  webhook documentation recommends using protected authorization fields rather than placing
  secrets in the URL.

### Integration Test Isolation

**Decision**: Use a dedicated `tests/integration` directory in each Python service, a registered
pytest `integration` marker, and `scripts/test-integration.sh` as the one local/CI command.
Exercise API routing with FastAPI TestClient and actual worker conversion/provider wiring with
HTTPX MockTransport at the outbound HTTP boundary. Parameterize one provider contract over each
supported adapter and use isolated fakes or ephemeral services for PostgreSQL, RabbitMQ,
object storage, and worker callbacks. Assert success/failure metric deltas at each boundary and
exactly one conversion terminal measurement. Any recorded fixtures are sanitized, offline-only,
and never refreshed by CI or the default command.

**Rationale**: The repository already uses HTTPX MockTransport and fakes in provider and pipeline
tests. This preserves realistic request construction/serialization while making accidental
external provider calls impossible in the test path and avoiding new test-server infrastructure.

**Alternatives considered**:

- Live OpenAI-compatible or Deepgram calls: rejected because they consume paid quota, depend on
  provider availability, and make CI nondeterministic.
- Testcontainers/WireMock for every provider case: not selected initially because existing
  HTTPX transport injection covers the adapter boundary without requiring Docker for the test
  suite.
- Record live responses during normal tests: rejected; optional capture is a separate explicit
  action, and checked-in fixtures must not contain credentials or sensitive user content.

The CI integration job installs the API and worker development dependencies, runs only the
integration-marked suites, and is supplied no real provider credentials. Existing unit jobs
exclude the integration marker so test suites remain distinct.

### Documentation and Code Standards

**Decision**: Preserve historically accurate `docs/architecture/v0.1.0.md` and
`docs/architecture/v0.2.0.md`, finalize `docs/architecture/v0.3.0.md` against the implemented
release, and retain a reusable `docs/architecture/TEMPLATE.md` for later releases. The v0.1.0
document describes only the initial OpenAI-compatible architecture; Deepgram belongs to v0.2.0.
The v0.3.0 document describes the PDF-to-audio flow, dependency and conversion metrics,
alerting, integrations, and release gates. Use Mermaid where it improves comprehension.

Use PEP 257-compatible docstrings for public Python functions, classes, adapters, settings, and
non-obvious business logic. Add TSDoc to applicable exported TypeScript interfaces, API client
functions, and configuration contracts. Comments explain rationale and constraints rather than
restating code. Keep existing Ruff/Prettier/ESLint checks; add root scripts for format and safe
lint fixes.

**Rationale**: The repository is a multi-service Python application with a React/TypeScript
frontend. The requested “transcription” flow does not exist in this codebase; architecture
documentation must describe the actual PDF-to-MP3 conversion path rather than misstate product
behavior.

## Source References

- Prometheus Python client: counters, histograms, HTTP exposition, and multiprocess constraints:
  <https://prometheus.github.io/client_python/>
  <https://prometheus.github.io/client_python/instrumenting/counter/>
  <https://prometheus.github.io/client_python/instrumenting/histogram/>
  <https://prometheus.github.io/client_python/exporting/http/>
  <https://prometheus.github.io/client_python/multiprocess/>
- Grafana configuration provisioning and environment-variable expansion:
  <https://grafana.com/docs/grafana/latest/administration/provisioning/>
- Grafana alert-rule/contact-point file provisioning:
  <https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/file-provisioning/>
- Grafana webhook authentication guidance:
  <https://grafana.com/docs/grafana/latest/alerting/configure-notifications/manage-contact-points/integrations/webhook-notifier/>
- HTTPX transports and test use:
  <https://www.python-httpx.org/advanced/transports/>
- Docker Desktop networking and host access:
  <https://docs.docker.com/desktop/features/networking/>
- Compose service networking:
  <https://docs.docker.com/compose/how-tos/networking/>
- Repository evidence: `services/api/app/main.py`, `services/worker/app/consumer/job_consumer.py`,
  `services/worker/app/pipeline/convert.py`, `services/worker/app/providers/`, both
  `pyproject.toml` files, `docker/`, `deploy/local/`, `deploy/helm/`, and
  `.github/workflows/ci.yml`.
