# Local Kubernetes workflow

This development setup runs PostgreSQL, RabbitMQ, RustFS S3 storage, the API,
worker, and web service in `kind`. RustFS is used because the upstream MinIO
container images referenced by the earlier setup are no longer available.
Provider credentials are required for an actual audio conversion. The
application and CI build the same three service images used by the Helm release.

## Prerequisites

- Docker
- `kind`, `kubectl`, Helm 3
- Python 3.12+, Node.js 24+
- An API key for the deployment-selected OpenAI-compatible or Deepgram speech provider

## Create the cluster and local secrets

```sh
kind create cluster --config deploy/local/kind.yaml
kubectl create namespace podpost-local
cp .env.example .env.local
```

Edit `.env.local` with local-only database, broker, object-store, worker-token,
and speech-provider key. Keep it private; the root `.gitignore` excludes it.
The checked-in values are disposable examples, not production credentials.
RustFS requires a base64-encoded 32-byte SSE-S3 master key; generate one locally
without printing it with:

```sh
printf 'RUSTFS_SSE_S3_MASTER_KEY=%s\n' "$(openssl rand -base64 32)" >> .env.local
```

Select the provider for the whole deployment in `deploy/local/values.yaml`.
The checked-in configuration retains the OpenAI-compatible default. For
For Deepgram, set these values and leave `textProvider` and `textModel` unset:

```yaml
speechProvider: deepgram
speechModel: aura-2-thalia-en
speechEndpoint: https://api.deepgram.com/v1
providerDisplayName: Deepgram
```

The upload page displays the configured provider before a PDF is submitted.

```sh
kubectl create secret generic podpost-local-secrets \
  --namespace podpost-local \
  --from-env-file=.env.local
kubectl apply --namespace podpost-local -f deploy/local/infra.yaml
kubectl rollout status --namespace podpost-local statefulset/podpost-postgres
kubectl rollout status --namespace podpost-local statefulset/podpost-rabbitmq
kubectl rollout status --namespace podpost-local statefulset/podpost-object-storage
kubectl wait --namespace podpost-local --for=condition=complete job/podpost-object-store-init --timeout=120s
```

RustFS provides the local S3-compatible endpoint. The API deletes source and
audio objects on conversion failure and configured expiration.

## Build, install, and access

```sh
docker build -f docker/api.Dockerfile -t podpost-api:dev .
docker build -f docker/worker.Dockerfile -t podpost-worker:dev .
docker build -f docker/web.Dockerfile -t podpost-web:dev .
kind load docker-image podpost-api:dev podpost-worker:dev podpost-web:dev --name podpost
helm upgrade --install podpost deploy/helm/podpost \
  --namespace podpost-local \
  --values deploy/local/values.yaml \
  --set images.api.repository=podpost-api \
  --set images.api.tag=dev \
  --set images.worker.repository=podpost-worker \
  --set images.worker.tag=dev \
  --set images.web.repository=podpost-web \
  --set images.web.tag=dev \
  --atomic --wait --timeout 15m
kubectl rollout status --namespace podpost-local deployment/podpost-api
kubectl rollout status --namespace podpost-local deployment/podpost-worker
kubectl rollout status --namespace podpost-local deployment/podpost-web
kubectl port-forward --namespace podpost-local service/podpost-web 8080:80
```

Open `http://localhost:8080`. Verify the API and disclosure through the same
origin:

```sh
curl --fail http://localhost:8080/api/v1/config
```

The local profile disables the Gateway resource and uses port-forwarding. Cloud
releases enable Gateway API and must provide a Gateway controller, a TLS
certificate Secret, and DNS for the configured hostname.

## Tests and diagnosis

```sh
(cd services/api && PYTHONPATH=. pytest -m "not integration" tests)
(cd services/worker && PYTHONPATH=. pytest -m "not integration" tests)
scripts/test-integration.sh
npm --prefix apps/web test
npm --prefix apps/web run build
helm lint deploy/helm/podpost
```

Inspect readiness and logs without printing Secret values:

```sh
kubectl get pods,services -n podpost-local
kubectl logs -n podpost-local deployment/podpost-api
kubectl logs -n podpost-local deployment/podpost-worker
curl --fail http://localhost:8080/health/ready
```

For a failed readiness check, verify the referenced Secrets, database and broker
service status, RustFS bucket, provider endpoint/model, and Gateway/TLS setup.
Deepgram cannot be combined with optional text preparation in this release. The
API and worker intentionally report safe dependency status rather than secret
or provider response details.

The chart uses rolling updates with readiness gates. Production releases should
use `helm upgrade --install --atomic --wait --timeout 15m` so a failed rollout is
automatically rolled back. Inspect history with `helm history RELEASE -n NAMESPACE`;
if a later manual rollback is needed, use
`helm rollback RELEASE REVISION -n NAMESPACE --wait --timeout 15m`.

The opt-in acceptance performance run uses 20 independent 30-page conversions
to measure the 95th-percentile 10-minute completion target and browser-visible
SSE update latency:

```sh
PODPOST_BASE_URL=https://your-deployment.example \
PODPOST_RUN_PERFORMANCE=true \
npm --prefix apps/web run test:e2e -- --grep "20 compatible"
```

It requires a configured deployment and a provider API key with sufficient
quota. It is intentionally excluded from routine CI to avoid provider costs.

## Local observability

Prometheus and Grafana run in Docker Compose (`deploy/observability/compose.yaml`)
alongside the kind deployment; the application itself stays in Kubernetes.

Prerequisites: a running local deployment (above), Docker with Compose v2, and
`kubectl` access to the `kind-podpost` context. Create the private settings
file from the "Local observability" block of `.env.example`:

```sh
sed -n '/Local observability/,$p' .env.example > .env.observability
# then set GRAFANA_ADMIN_PASSWORD, NTFY_TOPIC, and NTFY_TOKEN in .env.observability
```

Start and verify:

```sh
scripts/observability-up.sh
curl --fail http://127.0.0.1:18000/metrics   # API (port-forward to service 8000)
curl --fail http://127.0.0.1:18001/metrics   # worker (port-forward to service 8001)
docker compose --env-file .env.observability -f deploy/observability/compose.yaml ps
```

- Grafana: `http://127.0.0.1:3000`. Log in with `GRAFANA_ADMIN_USER` and
  `GRAFANA_ADMIN_PASSWORD` and open the **PodPost overview** dashboard. Alert
  rules are listed under **Alerting → Alert rules**, in the PodPost folder.
- Prometheus: `http://127.0.0.1:9090/targets` should show `podpost-api` and
  `podpost-worker` as `UP`.

The metrics port-forwards bind to loopback. On Linux they also bind to the
Docker bridge gateway, so Prometheus can reach them through
`host.docker.internal` (Compose maps it to `host-gateway`). Docker Desktop
provides that alias natively. The UI ports also bind to loopback, and the
metrics endpoints are never exposed through the web proxy or Gateway.

Alert notifications go to `${NTFY_BASE_URL}/${NTFY_TOPIC}` with
`Authorization: Bearer ${NTFY_TOKEN}`. The values are read from the
environment and are never written to provisioning files. To check delivery,
open **Alerting → Contact points → podpost-ntfy → Test** in Grafana. To verify
the rules without ntfy or any provider:

```sh
scripts/test-alert.sh
```

This starts an isolated Compose project (`podpost-alert-test`, ports 13000,
19090, and 18080) with a synthetic exporter and a local webhook receiver. It
checks that each rule goes from Pending to Firing after the 2-minute pending
period, that delivery uses the expected token, that a below-threshold signal
stays silent, and that no repeat notification arrives during the cooldown. It
then removes the project.

Diagnosis:

- A target is `DOWN` in Prometheus: check the port-forward logs in
  `${TMPDIR:-/tmp}/podpost-observability-{api,worker}.log` and confirm the pods
  are ready.
- Grafana shows no data: check that the datasource `Prometheus` is healthy under
  **Connections → Data sources**.
- Compose reports `set GRAFANA_ADMIN_PASSWORD`: `.env.observability` is
  missing a required value.

- `curl http://localhost:8080/metrics` through the web service returns the
  frontend's HTML page. That is expected: metrics are only available on the
  internal API and worker ports.

Stop with `scripts/observability-down.sh`. Add `--volumes` to also delete
stored metrics and Grafana state.

## Stop and reset local data

Stop `kubectl port-forward` with Ctrl-C, then remove the namespace and cluster:

```sh
kubectl delete namespace podpost-local
kind delete cluster --name podpost
```

Deleting the local namespace removes its development databases and files.
