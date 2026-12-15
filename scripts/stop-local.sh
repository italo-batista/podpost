#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="podpost-local"
CLUSTER="podpost"
KUBE_CONTEXT="kind-${CLUSTER}"
PORT_FORWARD_PID_FILE="${TMPDIR:-/tmp}/podpost-local-port-forward.pid"

command -v kind >/dev/null 2>&1 || {
  printf 'Erro: comando obrigatório não encontrado: kind\n' >&2
  exit 1
}

if [[ -f "$PORT_FORWARD_PID_FILE" ]]; then
  pid="$(cat "$PORT_FORWARD_PID_FILE")"
  if [[ "$pid" =~ ^[0-9]+$ ]]; then
    process="$(ps -p "$pid" -o command= 2>/dev/null || true)"
    case "$process" in
      *"kubectl --context $KUBE_CONTEXT port-forward --namespace $NAMESPACE service/podpost-web 8080:80"*)
        kill "$pid"
        for _ in {1..10}; do
          kill -0 "$pid" 2>/dev/null || break
          sleep 1
        done
        if kill -0 "$pid" 2>/dev/null; then
          printf 'Erro: não foi possível encerrar o port-forward (PID %s).\n' "$pid" >&2
          exit 1
        fi
        printf 'Port-forward encerrado.\n'
        ;;
      "")
        ;;
      *)
        printf 'PID %s não corresponde ao port-forward do PodPost; não foi encerrado.\n' "$pid" >&2
        ;;
    esac
  fi
  rm -f "$PORT_FORWARD_PID_FILE"
fi

if kind get clusters | grep -Fxq "$CLUSTER"; then
  kind delete cluster --name "$CLUSTER"
  printf 'Cluster %s removido; namespace %s e todos os serviços foram encerrados.\n' \
    "$CLUSTER" "$NAMESPACE"
else
  printf 'Cluster %s já está parado ou não existe.\n' "$CLUSTER"
fi
