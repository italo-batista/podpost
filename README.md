# PodPost

PodPost turns selectable-text PDFs into temporary MP3 audiobooks. It runs as a
React web app, a FastAPI API, and a separate conversion worker. Each Helm release
is configured independently; no provider credentials belong in the repository.

## Prerequisites

- Docker-compatible runtime
- Python 3.12+
- Node.js 24+
- `kind`, `kubectl`, Helm, and a Kubernetes Gateway API controller
- PostgreSQL, RabbitMQ, and private S3-compatible object storage
- OpenAI-compatible or Deepgram speech synthesis; optional text preparation
  requires the OpenAI-compatible provider

The application is designed for Kubernetes, including local development. Copy
`.env.example` to a private, ignored `.env` file and supply the deployment's
provider credentials and infrastructure endpoints using a secret manager.

## Configure and run

The step-by-step local MVP setup, from prerequisites through opening the app in
a browser, is documented in [`run_local.md`](run_local.md). More deployment
details and diagnostics are in [`deploy/local/README.md`](deploy/local/README.md).
Never commit populated secret values. `deploy/helm/podpost/values.yaml` contains
non-secret defaults; inject secret references through the cluster's secret
mechanism.

For focused development, install API dependencies with
`python -m pip install -e 'services/api[dev]'`, worker dependencies with
`python -m pip install -e 'services/worker[dev]'`, and frontend dependencies
with `npm --prefix apps/web ci`.

## Verify

```sh
(cd services/api && PYTHONPATH=. pytest -m "not integration" tests)
(cd services/worker && PYTHONPATH=. pytest -m "not integration" tests)
scripts/test-integration.sh      # offline API + worker integration suites
npm --prefix apps/web test
npm --prefix apps/web run build
```

`scripts/test-integration.sh` runs the `integration`-marked suites of both
services. They cover real FastAPI routing and persistence, adapter metrics, and
OpenAI-compatible/Deepgram provider contracts against intercepted HTTP
responses. The script removes provider credentials from the environment and
blocks escaped HTTP requests, so it never calls a paid provider.

CI runs unit and integration suites as separate jobs. It also validates the
OpenAPI and job schemas and the observability configuration, checks release
metadata, builds all three images, and lints the Helm chart. Tagged releases
reuse the same workflow and publish images only after it passes. Playwright
end-to-end tests require a running local deployment and are documented in the
local deployment guide.

## Observability and alerting

The API (`:8000/metrics`) and worker (`:8001/metrics`) expose Prometheus
metrics on their internal service ports only. They cover request counts,
latency, and 5xx failures; PostgreSQL, RabbitMQ, object-storage, and provider
attempts; and conversion outcomes. Neither endpoint is routed through the
public web proxy or Gateway. See
[`specs/003-platform-quality-assurance/contracts/metrics.md`](specs/003-platform-quality-assurance/contracts/metrics.md)
for metric names and labels.

With the application running in kind, copy the "Local observability" block of
`.env.example` to `.env.observability` (ignored by git), set a Grafana password
and your ntfy topic and token, then:

```sh
scripts/observability-up.sh     # port-forwards metrics, starts Prometheus + Grafana
scripts/observability-down.sh   # stops them (add --volumes to delete stored data)
scripts/test-alert.sh           # offline alert smoke test (~7 minutes)
```

Grafana runs at `http://127.0.0.1:3000` with the **PodPost overview**
dashboard and the provisioned alert rules. Prometheus runs at
`http://127.0.0.1:9090`. Alerts go to ntfy.sh. Each notification links to the
[failure-alert runbook](docs/runbooks/integration-failure-alert.md), which
also covers thresholds, anti-noise behavior, and how to test the real ntfy
contact point. Details are in
[`deploy/local/README.md`](deploy/local/README.md#local-observability).

## Code style and documentation

```sh
scripts/format.sh     # ruff format (API, worker) + prettier --write (web)
scripts/lint-fix.sh   # ruff check --fix (safe fixes) + eslint --fix
```

CI runs only the non-mutating checks (`ruff format --check`, `ruff check`,
`npm run format:check`, `npm run lint`). Run the scripts above before pushing.

- **Python:** write PEP 257 docstrings for modules, public classes and
  functions, adapters, settings classes, and non-obvious business rules. Use a
  one-line summary in the imperative mood, followed by details only when
  behavior, failure modes, or constraints are not obvious from the signature.
- **TypeScript:** write TSDoc (`/** ... */`) on exported functions, interfaces,
  and configuration contracts, using `@param`, `@returns`, and `@throws` where
  they add information.
- Comments explain intent, constraints, or rationale; they do not restate the
  code. When behavior changes, update the docstrings, README, and runbooks that
  describe it.
- For each release, add `docs/architecture/vX.Y.Z.md` from
  [`docs/architecture/TEMPLATE.md`](docs/architecture/TEMPLATE.md) and keep
  earlier release documents unchanged.

## Configuration and operations

Each release requires a public hostname, privacy-policy URL, deployment-level
speech provider/model selection, bounded upload/request/concurrency limits,
provider credentials, database, broker, and private object-storage scope.
Operators may choose `openai-compatible` or `deepgram`; all conversions in
that release use the selected provider. Deepgram uses its configured model for
voice selection and cannot be combined with optional text preparation. The
configured public provider label is shown before upload. Readiness fails closed
if a required setting or dependency is unavailable. The chart provisions the
application namespace and references externally managed infrastructure and
secrets.

Source PDFs and completed audio are private temporary objects. The API exposes
audio only after successful synthesis; expired files are cleaned up explicitly
and by object-store lifecycle policy. For setup failures, inspect API and worker
readiness first, then verify Gateway API controller status and the release's
secret references without printing secret contents.

See [`specs/001-podpost/`](specs/001-podpost/) for product requirements,
architecture, contracts, and implementation tasks.

## Release architecture

- [v0.1.0 - initial application](docs/architecture/v0.1.0.md)
- [v0.2.0 - deployment-selected Deepgram TTS](docs/architecture/v0.2.0.md)
- [v0.3.0 - metrics, alerting, integration tests, and release gates](docs/architecture/v0.3.0.md)
- [Template for future releases](docs/architecture/TEMPLATE.md)
