# Metrics Contract

## Exposure

- The API exposes `GET /metrics` on its internal service port 8000.
- The worker exposes `GET /metrics` on its existing internal listener at port 8001.
- Both responses use the Prometheus text exposition format and its registered content type.
- The endpoint is not proxied by the public web service or routed through the Gateway, and is
  not added to the public OpenAPI schema.
- Prometheus scrapes each service replica independently. `/metrics` requests are not included
  in application request counters.

## Metric Families

| Metric | Type | Labels | Meaning |
|---|---|---|---|
| `podpost_http_requests_total` | Counter | `service`, `provider`, `operation`, `method`, `status_class` | Completed API and worker HTTP requests |
| `podpost_http_request_duration_seconds` | Histogram | `service`, `provider`, `operation`, `method`, `status_class` | API and worker HTTP request duration |
| `podpost_http_failures_total` | Counter | `service`, `provider`, `operation`, `method`, `status_class` | API or worker HTTP requests ending in a server-side 5xx response |
| `podpost_integration_requests_total` | Counter | `service`, `integration`, `provider`, `operation`, `outcome`, `status_class` | Individual database, broker, storage, or provider operation attempts, including retries |
| `podpost_integration_request_duration_seconds` | Histogram | `service`, `integration`, `provider`, `operation`, `outcome` | Duration of each external integration attempt |
| `podpost_integration_failures_total` | Counter | `service`, `integration`, `provider`, `operation`, `error_type`, `status_class` | Failed external integration attempts |
| `podpost_conversions_total` | Counter | `service`, `provider`, `operation`, `outcome`, `error_type` | Accepted PDF-to-MP3 conversions reaching a terminal state |
| `podpost_conversion_duration_seconds` | Histogram | `service`, `provider`, `operation`, `outcome` | End-to-end conversion duration to the first terminal state |

`integration` is bounded to `postgresql`, `rabbitmq`, `object_storage`, `speech_provider`, and
`text_provider`. `operation`, `outcome`, `error_type`, and `status_class` use documented bounded
values. API/worker failures count server-side 5xx outcomes; client 4xx responses remain visible in the
request total and status labels but are not treated as service outages. Worker readiness requests
are measured; `/metrics` scrapes are excluded.

Labels must never contain a raw path, conversion identifier, filename, user text, SQL, message
body, object key, provider URL, credential, or exception/response body. Conversion counters and
duration observations are emitted only on the first terminal state transition.

## Compatibility

The metrics endpoint is an additive internal operational contract. Existing REST responses,
OpenAPI operations, conversion-job schema, callback behavior, and health readiness semantics
remain unchanged.
