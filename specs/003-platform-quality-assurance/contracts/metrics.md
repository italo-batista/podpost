# Metrics Contract

## Exposure

- The API exposes `GET /metrics` on its internal service port 8000.
- The worker exposes `GET /metrics` on its existing internal health port 8001.
- Both responses use the Prometheus text exposition format and its registered content type.
- The endpoint is not proxied by the public web service or routed through the Gateway, and is
  not added to the public OpenAPI schema.
- Prometheus scrapes each service replica independently. `/metrics` requests are not included
  in application request counters.

## Metric Families

| Metric | Type | Labels | Meaning |
|---|---|---|---|
| `podpost_http_requests_total` | Counter | `service`, `provider`, `operation`, `method`, `status_class` | Completed API HTTP requests |
| `podpost_http_request_duration_seconds` | Histogram | `service`, `provider`, `operation`, `method`, `status_class` | API request duration |
| `podpost_provider_requests_total` | Counter | `provider`, `operation`, `outcome` | Individual provider request attempts, including retries |
| `podpost_provider_request_duration_seconds` | Histogram | `provider`, `operation`, `outcome` | Provider request duration |
| `podpost_provider_failures_total` | Counter | `provider`, `operation`, `error_type`, `status_class` | Failed provider request attempts |

Labels use route templates and bounded categories. They must never contain a raw path, conversion
identifier, filename, user text, provider URL, credential, or exception/response body.

## Compatibility

The metrics endpoint is an additive internal operational contract. Existing REST responses,
OpenAPI operations, conversion-job schema, callback behavior, and health readiness semantics
remain unchanged.
