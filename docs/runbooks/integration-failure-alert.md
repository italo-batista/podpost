# Runbook: PodPost failure alerts

Applies to the four Grafana-managed rules in
`deploy/observability/grafana/provisioning/alerting/rules.yaml`. Each notification has a
`runbook_url` pointing to one of the sections below, plus the affected `service`,
`integration`, `provider`, `operation`, or `method` labels. Notifications never include
document content, conversion IDs, object keys, or credentials.

## How the alerts behave

| Setting | Value | Where to change it |
|---|---|---|
| Rate condition | failures / attempts > 10% with at least 20 attempts in 5 min (API and integrations) | `rules.yaml` query |
| Absolute condition | at least 5 failures in 5 min for one route, operation, or the conversion workflow | `rules.yaml` query |
| Pending period | condition must hold for 2 min before firing | `rules.yaml` `for` |
| Evaluation interval | 1 min | `rules.yaml` `interval` |
| Repeat (cooldown) | an unchanged firing group re-notifies at most every 30 min | `policies.yaml` `repeat_interval` |
| Grouping | `alertname`, `service`, `integration`, `provider`, `operation` | `policies.yaml` `group_by` |
| No data | treated as OK, so idle periods do not alert | `rules.yaml` `noDataState` |

How to avoid noise:

- Client errors (4xx) never count as API failures.
- The rate condition is ignored below 20 attempts, so a single failed request in a quiet
  period does not alert.
- Retries are counted per attempt. A provider that recovers on retry can still trigger
  the integration alert, which is intentional: it signals degradation before
  conversions fail.
- A resolved notification is sent once the condition clears.
- Conversion outcome series start at zero when the API starts. Other counter series
  appear on their first observation, so the very first failure of a never-seen
  route, operation, or error-type combination may be missing from `increase()`.
  Thresholds assume sustained failures, not single events.

First steps for any alert:

1. Open Grafana (`http://127.0.0.1:3000`, dashboard **PodPost overview**) and find the
   panel for the alerting signal. Check whether failures are still rising.
2. Check pod health without printing secrets:
   `kubectl get pods -n podpost-local` and
   `kubectl logs -n podpost-local deployment/podpost-api --since=15m` (or `podpost-worker`).
   Logs are JSON and redact tokens and conversion IDs.
3. In Prometheus (`http://127.0.0.1:9090`), confirm both targets are `UP` on `/targets`.
   A down target means missing data, not a healthy service.

## api-5xx-failures

**Symptoms.** `podpost_http_failures_total{service="api"}` is rising for one
`operation`/`method`. Users see "temporarily unavailable" errors or uploads failing
with 503.

**Diagnosis.**

- `POST /api/v1/conversions` returning 503 `conversion_unavailable` means storage,
  PostgreSQL, or RabbitMQ failed during intake. Check the **Dependencies** row for the
  same window.
- `GET .../audio` returning 503 `audio_unavailable` means an object-storage read failed.
- 503 `configuration_unavailable` or `database_unavailable` on every route means the API
  started with invalid configuration or lost its database. Check
  `curl http://127.0.0.1:18000/health/ready`.
- An unhandled 500 shows up as an error-level log in the API pod.

**Mitigation.** Restore the failing dependency (sections below). For a bad rollout,
roll back with `helm rollback podpost <REVISION> -n podpost-local --wait`. For a
configuration error, fix the values or Secret and restart:
`kubectl rollout restart deployment/podpost-api -n podpost-local`.

**Escalation.** If the alert lasts 30 minutes after mitigation, or every route fails,
escalate to the service owner with the dashboard screenshot and the alert labels.

**Recovery.** The alert resolves once the 5-minute window falls below both thresholds.
Confirm that an upload completes end to end.

## dependency-failures

The `integration` label identifies the dependency, and `error_type` (dashboard panel
**Failures by error type**) gives the category: `connection`, `timeout`,
`authentication`, `not_found`, `server_error`, `database_error`, `broker_error`, or
`unexpected`.

### PostgreSQL (`integration="postgresql"`)

**Diagnosis.** `kubectl get statefulset/podpost-postgres -n podpost-local`. Check pod
logs for connection limits or disk pressure. `connection` errors point to network or DNS
problems or a restarting pod. `database_error` points to query or schema problems, often
after a failed migration.

**Mitigation.** Restart a crashed PostgreSQL pod. Free disk space or expand the volume.
If a migration failed, roll back the API release.

### RabbitMQ (`integration="rabbitmq"`)

**Diagnosis.** `connect`/`publish_job` failures (API) block intake. `consume_job` failures
(worker) mean job processing raised an error and the message was requeued.
`invalid_response` on `consume_job` means malformed messages were discarded. Check
`kubectl logs statefulset/podpost-rabbitmq -n podpost-local` for memory or disk alarms.

**Mitigation.** Restart the broker or clear its resource alarm. The robust connection
reconnects automatically. Restart the worker if it stays disconnected; its readiness
probe reports `not_ready` until the broker is back.

### Object storage (`integration="object_storage"`)

**Diagnosis.** `authentication` points to rotated or invalid access keys in the Secret.
`not_found` on `object_head`/`object_read` points to deleted or expired artifacts or a
wrong bucket. `connection`/`timeout` point to an unavailable storage endpoint. Check
`kubectl get statefulset/podpost-object-storage -n podpost-local`.

**Mitigation.** Fix credentials or bucket configuration, then restart the API and worker.
Restore the storage pod.

**Escalation and recovery (all dependencies).** Escalate to the infrastructure owner if
the dependency stays down for more than 30 minutes. After recovery, confirm the API
readiness probe returns 200 and a new conversion completes.

## provider-failures

**Symptoms.** `integration="speech_provider"` (`speech_synthesis`) or
`integration="text_provider"` (`text_preparation`) attempts are failing for the
`provider` shown. Conversions slow down while retries run, then fail with
`provider_unavailable` or `provider_rejected_request`.

**Diagnosis.** Look at `error_type` and `status_class`:

- `authentication` (401/403): the API key in `SPEECH_PROVIDER_API_KEY` is invalid,
  expired, or lacks access to the configured model.
- `rate_limited` (429): quota or rate limit reached. Check the provider console.
- `server_error` (5xx) or `timeout`: provider outage or degradation. Check the
  provider's status page.
- `invalid_response`: the provider returned an empty body, a non-MP3 body, or malformed
  JSON. Check the configured endpoint and model.
- `client_error` (other 4xx): the request was rejected, usually because of an invalid
  model or voice.

**Mitigation.** Rotate the key in the Secret and restart the worker. Reduce load or
raise the quota. During an extended outage, switch the deployment to the other
supported provider (`speechProvider` in Helm values; Deepgram cannot be combined with
text preparation) and run `helm upgrade`.

**Escalation.** Open a ticket with the provider for outages lasting more than 30 minutes.
Include timestamps and status classes only, never document text or keys.

**Recovery.** Provider failure ratio returns under 10% and new conversions complete.
Failed conversions are not retried automatically. Users must upload again.

## conversion-failures

**Symptoms.** At least 5 conversions reached `failed` within 5 minutes.
`podpost_conversions_total{outcome="failure"}` by `error_type` shows the failure code.

**Diagnosis.**

- `provider_unavailable`, `provider_rejected_request`, `processing_timeout`: go to
  [provider-failures](#provider-failures). A matching provider alert usually fires too.
- `synthesis_failed`: internal worker error or an empty audio result. Check worker logs.
- `unsupported_pdf`, `no_extractable_text` (`provider="none"`): input problems. Many at
  once suggests a client sending invalid files, or a validation regression after a
  release.

**Mitigation.** Fix the underlying provider or dependency problem. For a validation
regression, roll back the release.

**Escalation and recovery.** Escalate if failures continue 30 minutes after the
underlying signal is healthy. The alert resolves when fewer than 5 failures fall
within 5 minutes.

## Verifying alert delivery

- `scripts/test-alert.sh` exercises every rule against synthetic metrics and a local
  webhook receiver. It never contacts providers or ntfy.sh.
- To check the real ntfy contact point: open Grafana, go to **Alerting → Contact points
  → podpost-ntfy → Test**, and confirm the message arrives on your ntfy topic. A 401/403
  from ntfy means `NTFY_TOKEN` is wrong or lacks write access to `NTFY_TOPIC`.
