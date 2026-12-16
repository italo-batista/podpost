"""Prometheus metrics owned by the worker service.

The worker measures its readiness endpoint and every external integration attempt:
speech/text provider HTTP calls (one sample per retry attempt), RabbitMQ consumption, and
object-storage operations. Conversion outcome metrics are owned by the API, which observes
the first terminal callback.

Label values come from fixed vocabularies; provider URLs, object keys, conversion IDs,
document text, and exception messages are never used as labels.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from time import perf_counter

import aio_pika.exceptions
import botocore.exceptions
import httpx
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram
from prometheus_client import generate_latest as _generate_latest

SERVICE = "worker"
NO_VALUE = "none"

REGISTRY = CollectorRegistry()

_HTTP_LABELS = ("service", "provider", "operation", "method", "status_class")
HTTP_REQUESTS = Counter(
    "podpost_http_requests_total",
    "Completed API and worker HTTP requests.",
    _HTTP_LABELS,
    registry=REGISTRY,
)
HTTP_DURATION = Histogram(
    "podpost_http_request_duration_seconds",
    "API and worker HTTP request duration.",
    _HTTP_LABELS,
    registry=REGISTRY,
)
HTTP_FAILURES = Counter(
    "podpost_http_failures_total",
    "API or worker HTTP requests ending in a server-side 5xx response.",
    _HTTP_LABELS,
    registry=REGISTRY,
)

INTEGRATION_REQUESTS = Counter(
    "podpost_integration_requests_total",
    "Individual database, broker, storage, or provider operation attempts, including retries.",
    ("service", "integration", "provider", "operation", "outcome", "status_class"),
    registry=REGISTRY,
)
INTEGRATION_DURATION = Histogram(
    "podpost_integration_request_duration_seconds",
    "Duration of each external integration attempt.",
    ("service", "integration", "provider", "operation", "outcome"),
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 120, 300),
    registry=REGISTRY,
)
INTEGRATION_FAILURES = Counter(
    "podpost_integration_failures_total",
    "Failed external integration attempts.",
    ("service", "integration", "provider", "operation", "error_type", "status_class"),
    registry=REGISTRY,
)


def generate_latest() -> tuple[bytes, str]:
    """Render the worker registry in Prometheus text format with its content type."""
    return _generate_latest(REGISTRY), CONTENT_TYPE_LATEST


def status_class(status_code: int | None) -> str:
    """Collapse an HTTP status code into ``1xx``..``5xx``, or ``none`` when absent."""
    if not status_code:
        return NO_VALUE
    return f"{status_code // 100}xx"


def _http_status(error: BaseException) -> int | None:
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code
    if isinstance(error, botocore.exceptions.ClientError):
        return error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return None


def _error_type_for_status(code: int) -> str:
    if code in (401, 403):
        return "authentication"
    if code == 404:
        return "not_found"
    if code == 429:
        return "rate_limited"
    return "client_error" if code < 500 else "server_error"


def classify_error(error: BaseException) -> tuple[str, str, str]:
    """Map an exception to bounded ``(outcome, error_type, status_class)`` labels.

    Only the exception's type and any HTTP status code are inspected; messages are ignored.
    ``ValueError``/``KeyError``/``TypeError``/``IndexError`` raised while interpreting a
    response (for example a non-MP3 body or malformed JSON) are ``invalid_response``.
    """
    if isinstance(
        error,
        TimeoutError
        | httpx.TimeoutException
        | botocore.exceptions.ConnectTimeoutError
        | botocore.exceptions.ReadTimeoutError,
    ):
        return "timeout", "timeout", NO_VALUE
    code = _http_status(error)
    if code:
        outcome = "client_error" if code < 500 else "server_error"
        return outcome, _error_type_for_status(code), status_class(code)
    if isinstance(
        error,
        httpx.TransportError
        | ConnectionError
        | OSError
        | botocore.exceptions.EndpointConnectionError
        | botocore.exceptions.ConnectionClosedError
        | aio_pika.exceptions.AMQPConnectionError,
    ):
        return "transport_error", "connection", NO_VALUE
    if isinstance(error, ValueError | KeyError | TypeError | IndexError):
        return "invalid_response", "invalid_response", NO_VALUE
    if isinstance(error, aio_pika.exceptions.AMQPError):
        return "server_error", "broker_error", NO_VALUE
    return "server_error", "unexpected", NO_VALUE


def record_integration(
    integration: str,
    operation: str,
    duration: float,
    error: BaseException | None = None,
    provider: str = NO_VALUE,
) -> None:
    """Record one integration attempt with its outcome."""
    if error is None:
        outcome, error_type, status = "success", NO_VALUE, NO_VALUE
    else:
        outcome, error_type, status = classify_error(error)
    INTEGRATION_REQUESTS.labels(SERVICE, integration, provider, operation, outcome, status).inc()
    INTEGRATION_DURATION.labels(SERVICE, integration, provider, operation, outcome).observe(
        duration
    )
    if error is not None:
        INTEGRATION_FAILURES.labels(
            SERVICE, integration, provider, operation, error_type, status
        ).inc()


@contextmanager
def observe_integration(
    integration: str, operation: str, provider: str | None = NO_VALUE
) -> Iterator[None]:
    """Measure the enclosed block as one integration attempt.

    Cancellation is re-raised without being recorded: it reflects shutdown, not a
    dependency failure.
    """
    provider = provider or NO_VALUE
    started = perf_counter()
    try:
        yield
    except asyncio.CancelledError:
        raise
    except Exception as error:
        record_integration(integration, operation, perf_counter() - started, error, provider)
        raise
    record_integration(integration, operation, perf_counter() - started, provider=provider)


def record_http_request(operation: str, method: str, status_code: int, duration: float) -> None:
    """Record one completed request on the worker's internal HTTP listener."""
    labels = (SERVICE, NO_VALUE, operation, method, status_class(status_code))
    HTTP_REQUESTS.labels(*labels).inc()
    HTTP_DURATION.labels(*labels).observe(duration)
    if status_code >= 500:
        HTTP_FAILURES.labels(*labels).inc()
