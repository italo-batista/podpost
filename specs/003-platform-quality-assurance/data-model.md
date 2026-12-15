# Data Model: Platform Quality Assurance Foundation

This feature adds no application database tables or message-schema fields. The entities below
are operational metric series, provisioned configuration, test fixtures, and release documents.

## API Request Measurement

Represents one completed HTTP request handled by the API.

| Field / label | Values and rules |
|---|---|
| `service` | Fixed service name, currently `api` |
| `provider` | Configured provider name or `none` where the request is not provider-specific |
| `operation` | Stable route name or route template; never a concrete ID/path value |
| `method` | Bounded HTTP method |
| `status_class` | Bounded class such as `2xx`, `4xx`, or `5xx` |
| request count | Increment once after the response is determined |
| duration | Seconds, observed once per completed request |

`/metrics` itself is excluded from request accounting to prevent scrape traffic from inflating
the application request rate.

## Provider Operation Measurement

Represents one outbound provider attempt made by the worker, including retry attempts.

| Field / label | Values and rules |
|---|---|
| `provider` | `openai-compatible`, `deepgram`, or another explicitly supported provider |
| `operation` | Bounded operation such as `speech_synthesis` or `text_preparation` |
| `outcome` | `success`, `client_error`, `server_error`, `timeout`, `transport_error`, or `invalid_response` |
| `error_type` | Bounded error category only; never raw exception text or response content |
| `status_class` | Bounded HTTP status class when an HTTP response exists; `none` otherwise |
| request count | Increment for each actual provider attempt, including retries |
| duration | Seconds for each provider attempt |
| failure count | Increment for failed attempts by provider, operation, and error category |

Provider labels are values from validated settings. Conversion IDs, text, filenames, provider
URLs, credentials, and raw response bodies are never labels or metric values.

## Alert Policy

Grafana-provisioned alert resources evaluate failure series and route notifications.

| Field | Default / validation |
|---|---|
| rate threshold | Failure rate above 10% |
| minimum traffic | At least 20 provider requests in the rolling 5-minute window |
| absolute failure threshold | At least 5 failures for one provider in 5 minutes |
| trigger condition | Either rate condition or absolute provider failure condition |
| pending duration | 2 minutes continuously true before firing |
| repeat interval | At most one repeated notification per 30 minutes for the same alert group |
| destination | ntfy.sh topic selected through environment configuration |
| credentials | Supplied as environment variables to Grafana; never stored in provisioning files |

Thresholds and intervals are adjustable in version-controlled provisioning configuration.
Rule labels and annotations identify the provider/operation category and runbook without
including user data or secrets.

## Integration Fixture

An offline scenario keyed by provider and operation, with a deterministic HTTP response or
timeout, expected application result, expected safe failure category, and expected metric delta.
Fixtures contain synthetic input and sanitized response bodies only. Live recordings are
separate, explicit actions and are not part of CI or the standard integration-test command.

## Architecture Document

Each release overview has a version, release date, component inventory, conversion-flow
diagram, dependency inventory, and observability/alerting topology. `TEMPLATE.md` provides the
same sections with release-specific placeholders for v0.2.0 and later updates.
