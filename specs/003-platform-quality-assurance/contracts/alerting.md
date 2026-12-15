# Alerting Contract

## Evaluation and Routing

- Grafana Unified Alerting owns the provisioned alert rules, contact point, notification
  templates, and repeat policy. No separate Alertmanager is required for the local Compose
  profile.
- Alert rule files and notification policy files are version-controlled under
  `deploy/observability/grafana/provisioning/alerting/`.
- The ntfy.sh topic is selected by environment configuration. Authorization credentials are
  provided using Grafana's protected webhook authorization setting and an environment variable.
- The alert payload contains alert name, provider/operation labels, summary, runbook link, and
  firing/resolved state only; it excludes credentials and request content.

## Default Rules

Fire when either:

1. The provider failure rate exceeds 10% with at least 20 provider requests in a 5-minute
   window; or
2. One provider accumulates at least 5 failures in a 5-minute window.

Require the condition to persist for 2 minutes. Repeat the same grouped notification no more
often than every 30 minutes. Rule values remain adjustable in the provisioned files.

## Verification

The local test profile emits synthetic failures using the production metric names and labels.
The alert smoke test verifies the pending-to-firing transition and routes to a dedicated test
topic or local webhook receiver. It does not call any speech or text provider. A separate
manual contact-point check verifies environment-based authorization and ntfy delivery.
