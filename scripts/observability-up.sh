#!/usr/bin/env bash
# Start local observability for a running kind deployment of PodPost.
#
# 1. Port-forwards the internal API (host 18000 -> service 8000) and worker
#    (host 18001 -> service 8001) metrics endpoints. They bind to loopback; on Linux they
#    also bind to the Docker bridge gateway so Compose containers can reach them via
#    host-gateway. Neither address is publicly routable.
# 2. Starts Prometheus and Grafana with deploy/observability/compose.yaml.
#
# Requires .env.observability (copy the "Local observability" block of .env.example).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

NAMESPACE="${PODPOST_NAMESPACE:-podpost-local}"
KUBE_CONTEXT="${PODPOST_KUBE_CONTEXT:-kind-podpost}"
ENV_FILE="${OBSERVABILITY_ENV_FILE:-.env.observability}"
STATE_DIR="${TMPDIR:-/tmp}"
COMPOSE_FILE="deploy/observability/compose.yaml"

fail() {
  printf 'Error: %s\n' "$1" >&2
  exit 1
}

for command in docker kubectl curl; do
  command -v "$command" >/dev/null 2>&1 || fail "required command not found: $command"
done
docker info >/dev/null 2>&1 || fail "Docker is not available."
[[ -f "$ENV_FILE" ]] ||
  fail "$ENV_FILE not found. Copy the 'Local observability' block of .env.example and set its values."
kubectl --context "$KUBE_CONTEXT" get namespace "$NAMESPACE" >/dev/null 2>&1 ||
  fail "namespace $NAMESPACE not found in context $KUBE_CONTEXT. Start PodPost with scripts/start-local.sh first."

address="127.0.0.1"
if [[ "$(uname -s)" == "Linux" ]]; then
  gateway="$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}' 2>/dev/null || true)"
  [[ -n "$gateway" ]] && address="$address,$gateway"
fi

start_forward() {
  local name="$1" service="$2" ports="$3" host_port="${3%%:*}"
  local pid_file="$STATE_DIR/podpost-observability-$name.pid"
  local log_file="$STATE_DIR/podpost-observability-$name.log"
  if [[ -f "$pid_file" ]] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
    printf 'Port-forward %s already running (PID %s).\n' "$name" "$(cat "$pid_file")"
  else
    nohup kubectl --context "$KUBE_CONTEXT" port-forward --namespace "$NAMESPACE" \
      --address "$address" "service/$service" "$ports" >"$log_file" 2>&1 </dev/null &
    printf '%s\n' "$!" >"$pid_file"
  fi
  for _ in {1..30}; do
    if curl --silent --fail --max-time 2 "http://127.0.0.1:$host_port/metrics" >/dev/null; then
      printf '%s metrics: http://127.0.0.1:%s/metrics\n' "$name" "$host_port"
      return 0
    fi
    kill -0 "$(cat "$pid_file")" 2>/dev/null || fail "port-forward $name exited; see $log_file"
    sleep 1
  done
  fail "http://127.0.0.1:$host_port/metrics did not respond; see $log_file"
}

start_forward api podpost-api 18000:8000
start_forward worker podpost-worker 18001:8001

docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" up -d

grafana_port="$(grep -E '^GRAFANA_PORT=' "$ENV_FILE" | cut -d= -f2 || true)"
prometheus_port="$(grep -E '^PROMETHEUS_PORT=' "$ENV_FILE" | cut -d= -f2 || true)"
printf 'Prometheus: http://127.0.0.1:%s/targets\n' "${prometheus_port:-9090}"
printf 'Grafana:    http://127.0.0.1:%s (dashboard "PodPost overview")\n' "${grafana_port:-3000}"
