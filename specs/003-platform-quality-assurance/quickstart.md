# Quickstart: Validate Platform Quality Assurance

This guide describes the planned verification workflow. The implementation phase will add the
commands and files referenced here.

## Prerequisites

- Python 3.12 and the API/worker development dependencies
- Docker with Compose support
- A running local kind/Kubernetes PodPost deployment for scraping real service metrics
- `kubectl` configured for the local PodPost cluster

## Run the Isolated Integration Suite

Install the service development dependencies if needed:

```sh
python -m pip install -e 'services/api[dev]' -e 'services/worker[dev]'
```

Run the one-command integration gate:

```sh
scripts/test-integration.sh
```

The script runs the API and worker integration-marked suites. The API suite exercises
configuration loading, real FastAPI routing and serialization, and `/metrics`. The worker suite
exercises the conversion/provider path against HTTPX-intercepted synthetic responses for
success, authentication failure, rate limiting, timeout, malformed response, and server error.
All provider endpoints use test fixtures and no live provider credential is supplied.

## Start Local Observability

Create a private environment file from the checked-in example and set a Grafana admin password,
ntfy topic, and ntfy authorization token. Do not commit the private file or copy its values into
provisioning YAML.

Start the application-facing local port-forwards and Compose stack:

```sh
scripts/observability-up.sh
```

The script forwards the internal API service to host port 18000 and worker service to 18001,
then starts `deploy/observability/compose.yaml`. Prometheus scrapes those endpoints from the
Docker Desktop host alias; Linux Compose configuration supplies a host-gateway mapping.
Prometheus and Grafana UI ports bind to loopback. The app metrics endpoints remain absent from
the public Nginx/Gateway path.

Verify:

```sh
curl --fail http://127.0.0.1:18000/metrics
curl --fail http://127.0.0.1:18001/metrics
docker compose -f deploy/observability/compose.yaml ps
```

Open Grafana at `http://127.0.0.1:3000` and confirm its provisioned datasource and dashboard
show request throughput, error rate, latency, and provider health.

## Verify Alert Delivery

Validate Compose and Prometheus configuration before starting the stack:

```sh
docker compose -f deploy/observability/compose.yaml config --quiet
```

Run the non-production alert smoke test:

```sh
scripts/test-alert.sh
```

The test profile emits synthetic provider failures with bounded labels, waits for the provisioned
rule's 2-minute pending duration, verifies that Grafana enters the firing state, and checks
delivery to a test ntfy topic or local webhook receiver. It never uses the configured speech
provider API key. The runbook documents the expected notification and cooldown behavior.

## Formatting and Linting

```sh
scripts/format.sh
scripts/lint-fix.sh
```

CI continues to run non-mutating `ruff format --check`, Ruff lint, Prettier check, and ESLint.
