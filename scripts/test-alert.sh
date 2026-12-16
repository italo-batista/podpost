#!/usr/bin/env bash
# Alert smoke test for the provisioned Grafana rules, contact point, and policy.
#
# Starts an isolated copy of the observability stack (Compose project "podpost-alert-test")
# with the alert-test profile: Prometheus scrapes a synthetic exporter that emits the
# production metric names, and the ntfy contact point is pointed at a local webhook
# receiver. Verifies, for the API, dependency, provider, and conversion rules:
#   1. provisioning loaded all four rules;
#   2. each threshold-crossing signal goes Pending, then fires after the 2m pending period;
#   3. a firing notification reaches the receiver with the environment-supplied token;
#   4. the below-threshold object_storage signal never alerts;
#   5. no repeat notification arrives for an unchanged firing group (cooldown).
# No provider credentials are used and no provider, ntfy.sh, or other external endpoint is
# contacted. Expect a runtime of about 6-8 minutes.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="$ROOT_DIR/deploy/observability/compose.yaml"
PROJECT="podpost-alert-test"
FIRING_TIMEOUT_SECONDS="${FIRING_TIMEOUT_SECONDS:-600}"
COOLDOWN_OBSERVE_SECONDS="${COOLDOWN_OBSERVE_SECONDS:-150}"
KEEP_STACK="${KEEP_STACK:-false}"

export GRAFANA_PORT="${ALERT_TEST_GRAFANA_PORT:-13000}"
export PROMETHEUS_PORT="${ALERT_TEST_PROMETHEUS_PORT:-19090}"
export WEBHOOK_RECEIVER_PORT="${ALERT_TEST_WEBHOOK_PORT:-18080}"
export PROMETHEUS_CONFIG="prometheus-alert-test.yml"
export GRAFANA_ADMIN_USER="admin"
GRAFANA_ADMIN_PASSWORD="alert-test-$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')"
export GRAFANA_ADMIN_PASSWORD
export NTFY_BASE_URL="http://webhook-receiver:8080"
export NTFY_TOPIC="podpost-alert-test"
NTFY_TOKEN="test-token-$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')"
export NTFY_TOKEN
export PODPOST_RUNBOOK_URL="https://example.invalid/runbook"

EXPECTED_RULES=(
  "PodPost API 5xx failures"
  "PodPost dependency failures"
  "PodPost provider operation failures"
  "PodPost conversion failures"
)

compose() { docker compose -p "$PROJECT" -f "$COMPOSE_FILE" --profile alert-test "$@"; }
log() { printf '[test-alert] %s\n' "$*"; }
fail() {
  printf '[test-alert] FAIL: %s\n' "$*" >&2
  compose logs --tail 40 grafana >&2 || true
  exit 1
}
cleanup() {
  if [[ "$KEEP_STACK" != "true" ]]; then
    compose down -v --remove-orphans >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

grafana() { curl --silent --fail -u "admin:$GRAFANA_ADMIN_PASSWORD" "http://127.0.0.1:$GRAFANA_PORT$1"; }
notifications() { curl --silent --fail "http://127.0.0.1:$WEBHOOK_RECEIVER_PORT/notifications"; }

command -v docker >/dev/null || fail "docker is required"
command -v python3 >/dev/null || fail "python3 is required"

log "validating Compose configuration"
compose config --quiet

log "starting isolated stack (project $PROJECT)"
compose down -v --remove-orphans >/dev/null 2>&1 || true
compose up -d --quiet-pull

log "waiting for Grafana"
for _ in $(seq 1 60); do
  grafana /api/health >/dev/null 2>&1 && break
  sleep 2
done
grafana /api/health >/dev/null || fail "Grafana did not become healthy"

log "checking provisioned alert rules, contact point, and policy"
rules_json="$(grafana /api/v1/provisioning/alert-rules)" || fail "cannot list alert rules"
for title in "${EXPECTED_RULES[@]}"; do
  RULES="$rules_json" TITLE="$title" python3 -c '
import json, os, sys
rules = json.loads(os.environ["RULES"])
match = [r for r in rules if r["title"] == os.environ["TITLE"]]
sys.exit(0 if match and match[0]["for"] == "2m" else 1)' || fail "rule '$title' missing or without 2m pending"
done
grafana /api/v1/provisioning/contact-points | grep -q '"podpost-ntfy"' || fail "contact point missing"
grafana /api/v1/provisioning/policies | grep -q '"repeat_interval":"30m"' || fail "30m repeat policy missing"
dashboard="$(grafana /api/dashboards/uid/podpost-overview)" || fail "dashboard not provisioned"
[[ "$dashboard" == *'"title":"PodPost overview"'* ]] || fail "unexpected dashboard"

log "waiting for Prometheus to scrape the synthetic exporter"
for _ in $(seq 1 30); do
  up="$(curl --silent "http://127.0.0.1:$PROMETHEUS_PORT/api/v1/query?query=up" || true)"
  [[ "$up" == *'"value":['*'"1"]'* ]] && break
  sleep 2
done
[[ "$up" == *'"1"]'* ]] || fail "Prometheus is not scraping the simulator"

log "waiting for Pending -> Firing and notification delivery (up to ${FIRING_TIMEOUT_SECONDS}s)"
seen_pending=""
deadline=$((SECONDS + FIRING_TIMEOUT_SECONDS))
while ((SECONDS < deadline)); do
  states="$(grafana /api/prometheus/grafana/api/v1/rules || true)"
  if [[ -z "$seen_pending" && "$states" == *'"state":"pending"'* ]]; then
    seen_pending="yes"
    log "observed Pending state"
  fi
  delivered="$(notifications || echo '[]')"
  if NOTES="$delivered" python3 - "${EXPECTED_RULES[@]}" <<'PY'
import json, os, sys
notes = json.loads(os.environ["NOTES"])
fired = {
    alert["labels"].get("alertname")
    for note in notes
    if note["authorized"]
    for alert in note["alerts"]
    if alert["status"] == "firing"
}
sys.exit(0 if set(sys.argv[1:]) <= fired else 1)
PY
  then
    break
  fi
  sleep 10
done
((SECONDS < deadline)) || fail "not every rule delivered a firing notification in time: $(notifications)"
[[ -n "$seen_pending" ]] || fail "rules fired without an observed Pending period"
log "all four rules fired and delivered authorized notifications"

check_state() {
  NOTES="$(notifications)" python3 - <<'PY'
import json, os, sys
notes = json.loads(os.environ["NOTES"])
if any(not n["authorized"] for n in notes):
    sys.exit("a notification was sent without the expected authorization token")
below = [
    a for n in notes for a in n["alerts"]
    if a["labels"].get("integration") == "object_storage"
]
if below:
    sys.exit(f"below-threshold object_storage signal alerted: {below}")
firing = {}
for n in notes:
    keys = {a["labels"].get("alertname") for a in n["alerts"] if a["status"] == "firing"}
    for key in keys:
        firing[key] = firing.get(key, 0) + 1
print(json.dumps(firing, sort_keys=True))
PY
}

initial_counts="$(check_state)" || fail "suppression check failed"
log "below-threshold signal suppressed; notifications per rule: $initial_counts"

log "observing ${COOLDOWN_OBSERVE_SECONDS}s for repeat notifications (cooldown 30m)"
sleep "$COOLDOWN_OBSERVE_SECONDS"
final_counts="$(check_state)" || fail "suppression check failed after cooldown window"
[[ "$final_counts" == "$initial_counts" ]] ||
  fail "repeat notification sent during cooldown: before=$initial_counts after=$final_counts"

log "PASS: threshold firing, pending period, delivery, suppression, and cooldown verified"
