#!/usr/bin/env bash
# Stop the local observability stack and its metrics port-forwards.
# Pass --volumes to also delete stored Prometheus data and Grafana state.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

ENV_FILE="${OBSERVABILITY_ENV_FILE:-.env.observability}"
STATE_DIR="${TMPDIR:-/tmp}"
down_args=(down --remove-orphans)
[[ "${1:-}" == "--volumes" ]] && down_args+=(--volumes)

for name in api worker; do
  pid_file="$STATE_DIR/podpost-observability-$name.pid"
  [[ -f "$pid_file" ]] || continue
  pid="$(cat "$pid_file")"
  if [[ "$pid" =~ ^[0-9]+$ ]] &&
    ps -p "$pid" -o command= 2>/dev/null | grep -Fq 'port-forward'; then
    kill "$pid"
    printf 'Stopped %s port-forward (PID %s).\n' "$name" "$pid"
  fi
  rm -f "$pid_file"
done

if [[ -f "$ENV_FILE" ]]; then
  docker compose --env-file "$ENV_FILE" -f deploy/observability/compose.yaml "${down_args[@]}"
else
  # Interpolation needs placeholder values even when only stopping containers.
  GRAFANA_ADMIN_PASSWORD=unused NTFY_TOPIC=unused NTFY_TOKEN=unused \
    docker compose -f deploy/observability/compose.yaml "${down_args[@]}"
fi
