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
(cd services/api && pytest)
(cd services/worker && pytest)
npm --prefix apps/web test
npm --prefix apps/web run build
```

CI additionally validates the OpenAPI and job schemas, builds all three images,
and lints the Helm chart. Playwright end-to-end tests require a running local
deployment and are documented in the local deployment guide.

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
- [v0.3.0 - platform quality assurance target](docs/architecture/v0.3.0.md)
