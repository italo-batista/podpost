# Data Model: Platform Quality Assurance Foundation

This feature adds no application database tables or message-schema fields. The entities below
describe Prometheus measurements, provisioned alert configuration, isolated test scenarios, and
release documentation.

## Service HTTP Request Measurement

Represents one completed HTTP request handled by the API or worker service.

| Field / label | Values and rules |
|---|---|
| `service` | Fixed service name, currently `api` or `worker` |
| `provider` | Configured provider name or `none` where the request is not provider-specific |
| `operation` | Stable route name or route template; never a concrete ID/path value |
| `method` | Bounded HTTP method |
| `status_class` | Bounded class such as `2xx`, `4xx`, or `5xx` |
| request count | Increment once after the response is determined |
| duration | Seconds, observed once per completed request |
| failure count | Increment once for a server-side failed request (5xx); client 4xx responses remain visible in status labels |

`/metrics` itself is excluded from request accounting to prevent scrape traffic from inflating
application request rates.

## External Integration Measurement

Represents one operation attempt against an external integration, including retries.

| Field / label | Values and rules |
|---|---|
| `service` | Fixed owner name, currently `api` or `worker` |
| `integration` | `postgresql`, `rabbitmq`, `object_storage`, `speech_provider`, or `text_provider` |
| `provider` | Configured provider name for provider integrations; `none` otherwise |
| `operation` | Bounded operation name such as `query`, `publish_job`, `consume_job`, `object_read`, `object_write`, `speech_synthesis`, or `text_preparation` |
| `outcome` | `success`, `client_error`, `server_error`, `timeout`, `transport_error`, or `invalid_response` |
| `error_type` | Bounded error category only; never raw exception text or response content |
| `status_class` | Bounded HTTP status class when an HTTP response exists; `none` otherwise |
| request count | Increment for each actual integration attempt, including retries |
| duration | Seconds for each integration attempt |
| failure count | Increment for each unsuccessful integration attempt |

Database, broker, storage, and provider operations are measured at their adapter or operation
boundaries. SQL text, message bodies, object keys, conversion IDs, filenames, URLs, credentials,
and raw response bodies are never labels or metric values. Operations without an HTTP status use
the bounded `none` status label and a normalized `error_type`.

## Conversion Workflow Measurement

Represents one accepted PDF-to-MP3 conversion from submission to its first terminal callback.

| Field / label | Values and rules |
|---|---|
| `service` | Fixed owner name `api`, where the first terminal callback is measured |
| `provider` | Configured speech provider or `none` if synthesis was not reached |
| `operation` | Fixed operation name `pdf_to_mp3` |
| `outcome` | `success` or `failure` |
| `error_type` | Bounded terminal failure code or `none` on success |
| conversion count | Increment once on the first terminal state transition |
| duration | Seconds from accepted conversion creation to its first terminal transition |

Terminal callbacks are idempotent for measurement purposes: retries or duplicate callbacks must
not increment conversion count or observe duration more than once.

## Alert Policy

Grafana-provisioned alert resources evaluate API, external-integration, and conversion failure
series and route notifications.

| Field | Default / validation |
|---|---|
| `signal_scope` | `api_request`, `integration`, `provider_operation`, or `conversion_workflow` |
| rate threshold | Failure rate above 10% |
| minimum traffic | At least 20 operations in the rolling 5-minute window |
| absolute failure threshold | At least 5 failures for one API route, integration/provider operation, or conversion workflow in 5 minutes |
| trigger condition | Either rate condition or absolute failure condition |
| evaluation window | 5 minutes |
| pending duration | 2 minutes continuously true before firing |
| repeat interval | At most one repeated notification per 30 minutes for the same alert group |
| destination | ntfy.sh topic selected through environment configuration |
| credentials | Supplied as environment variables to Grafana; never stored in provisioning files |

Thresholds and intervals are adjustable in version-controlled provisioning configuration.
Rule labels and annotations identify the service/integration/operation category and runbook
without including user data or secrets.
The 10% rate condition applies to API and integration signals with the minimum traffic threshold;
conversion failures use the absolute failure threshold.

## Architecture Document

Each release overview has a version, release date, component inventory, conversion-flow
diagram, dependency inventory, and observability/alerting topology. `TEMPLATE.md` provides the
reusable structure. The v0.1.0 and v0.2.0 documents remain historically accurate; the v0.3.0
overview is finalized against the implemented release.
