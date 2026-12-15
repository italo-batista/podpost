#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

NAMESPACE="podpost-local"
CLUSTER="podpost"
KUBE_CONTEXT="kind-${CLUSTER}"
PORT_FORWARD_PID_FILE="${TMPDIR:-/tmp}/podpost-local-port-forward.pid"
PORT_FORWARD_LOG="${TMPDIR:-/tmp}/podpost-local-port-forward.log"

fail() {
  printf 'Erro: %s\n' "$1" >&2
  exit 1
}

for command in docker kind kubectl helm curl; do
  command -v "$command" >/dev/null 2>&1 || fail "comando obrigatório não encontrado: $command"
done

docker info >/dev/null 2>&1 || fail "Docker não está disponível. Inicie o Docker Desktop e tente novamente."
[[ -f .env.local ]] || fail "arquivo .env.local não encontrado. Crie-o a partir de .env.example e configure os valores locais."
grep -Eq '^SPEECH_PROVIDER_API_KEY=.' .env.local ||
  fail "SPEECH_PROVIDER_API_KEY não está configurada em .env.local."
grep -Eq '^RUSTFS_SSE_S3_MASTER_KEY=.' .env.local ||
  fail "RUSTFS_SSE_S3_MASTER_KEY não está configurada em .env.local."
if grep -Fq 'replace-with-base64-encoded-32-byte-key' .env.local; then
  fail "Gere uma chave SSE-S3 e substitua o valor de exemplo em .env.local."
fi

if ! kind get clusters | grep -Fxq "$CLUSTER"; then
  kind create cluster --config deploy/local/kind.yaml --wait 120s
fi

kubectl --context "$KUBE_CONTEXT" create namespace "$NAMESPACE" \
  --dry-run=client -o yaml |
  kubectl --context "$KUBE_CONTEXT" apply -f -
kubectl --context "$KUBE_CONTEXT" create secret generic podpost-local-secrets \
  --namespace "$NAMESPACE" \
  --from-env-file=.env.local \
  --dry-run=client -o yaml | kubectl --context "$KUBE_CONTEXT" apply -f -

kubectl --context "$KUBE_CONTEXT" apply \
  --namespace "$NAMESPACE" -f deploy/local/infra.yaml
kubectl --context "$KUBE_CONTEXT" rollout status \
  --namespace "$NAMESPACE" statefulset/podpost-postgres --timeout=5m
kubectl --context "$KUBE_CONTEXT" rollout status \
  --namespace "$NAMESPACE" statefulset/podpost-rabbitmq --timeout=5m
kubectl --context "$KUBE_CONTEXT" rollout status \
  --namespace "$NAMESPACE" statefulset/podpost-object-storage --timeout=5m
kubectl --context "$KUBE_CONTEXT" wait --namespace "$NAMESPACE" \
  --for=condition=complete job/podpost-object-store-init \
  --timeout=120s

docker build -f docker/api.Dockerfile -t podpost-api:dev .
docker build -f docker/worker.Dockerfile -t podpost-worker:dev .
docker build -f docker/web.Dockerfile -t podpost-web:dev .
kind load docker-image \
  podpost-api:dev podpost-worker:dev podpost-web:dev \
  --name "$CLUSTER"

helm upgrade --kube-context "$KUBE_CONTEXT" --install podpost deploy/helm/podpost \
  --namespace "$NAMESPACE" \
  --values deploy/local/values.yaml \
  --set images.api.repository=podpost-api \
  --set images.api.tag=dev \
  --set images.worker.repository=podpost-worker \
  --set images.worker.tag=dev \
  --set images.web.repository=podpost-web \
  --set images.web.tag=dev \
  --atomic --wait --timeout 15m

if [[ -f "$PORT_FORWARD_PID_FILE" ]]; then
  existing_pid="$(cat "$PORT_FORWARD_PID_FILE")"
  if [[ "$existing_pid" =~ ^[0-9]+$ ]] &&
    ps -p "$existing_pid" -o command= 2>/dev/null |
      grep -Fq \
        'kubectl --context kind-podpost port-forward --namespace podpost-local service/podpost-web 8080:80'; then
    printf 'Port-forward já está em execução (PID %s).\n' "$existing_pid"
  else
    rm -f "$PORT_FORWARD_PID_FILE"
  fi
fi

if [[ ! -f "$PORT_FORWARD_PID_FILE" ]]; then
  nohup kubectl --context "$KUBE_CONTEXT" port-forward \
    --namespace "$NAMESPACE" \
    service/podpost-web \
    8080:80 >"$PORT_FORWARD_LOG" 2>&1 </dev/null &
  printf '%s\n' "$!" >"$PORT_FORWARD_PID_FILE"
fi

port_forward_pid="$(cat "$PORT_FORWARD_PID_FILE")"
for _ in {1..30}; do
  if ! kill -0 "$port_forward_pid" 2>/dev/null; then
    printf 'O port-forward encerrou inesperadamente. Verifique %s.\n' \
      "$PORT_FORWARD_LOG" >&2
    exit 1
  fi
  if curl --silent --fail --max-time 2 http://localhost:8080/health/ready >/dev/null; then
    printf 'PodPost está pronto: http://localhost:8080\n'
    exit 0
  fi
  sleep 1
done

printf 'Não foi possível acessar http://localhost:8080/health/ready.\n' >&2
printf 'Verifique o port-forward em %s e os pods com kubectl --context %s get pods -n %s.\n' \
  "$PORT_FORWARD_LOG" "$KUBE_CONTEXT" "$NAMESPACE" >&2
exit 1
