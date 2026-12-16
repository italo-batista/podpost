"""Prometheus metrics owned by the API service.

All metric families live in a service-local registry exposed at the internal ``/metrics``
route. Label values come from small fixed vocabularies (route templates, operation names,
outcome and error categories). Identifiers, filenames, SQL text, object keys, URLs, and
exception messages are never used as label values.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from time import perf_counter

import aio_pika.exceptions
import botocore.exceptions
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram
from prometheus_client import generate_latest as _generate_latest
from sqlalchemy import exc as sa_exc
from starlette.types import ASGIApp, Message, Receive, Scope, Send

SERVICE = "api"
NO_VALUE = "none"
METRICS_PATH = "/metrics"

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
    "API and worker HTTP request duration until the response status is sent.",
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
    registry=REGISTRY,
)
INTEGRATION_FAILURES = Counter(
    "podpost_integration_failures_total",
    "Failed external integration attempts.",
    ("service", "integration", "provider", "operation", "error_type", "status_class"),
    registry=REGISTRY,
)

CONVERSIONS = Counter(
    "podpost_conversions_total",
    "Accepted PDF-to-MP3 conversions reaching a terminal state.",
    ("service", "provider", "operation", "outcome", "error_type"),
    registry=REGISTRY,
)
CONVERSION_DURATION = Histogram(
    "podpost_conversion_duration_seconds",
    "End-to-end conversion duration from acceptance to the first terminal state.",
    ("service", "provider", "operation", "outcome"),
    buckets=(1, 5, 10, 30, 60, 120, 300, 600, 1200, 1800, 3600),
    registry=REGISTRY,
)

# Failure codes reported before speech synthesis starts; their conversions never reached a
# provider, so they are labeled with provider="none".
_PRE_SYNTHESIS_FAILURES = {"unsupported_pdf", "no_extractable_text"}


def generate_latest() -> tuple[bytes, str]:
    """Render the API registry in Prometheus text format with its content type."""
    return _generate_latest(REGISTRY), CONTENT_TYPE_LATEST


def status_class(status_code: int | None) -> str:
    """Collapse an HTTP status code into ``1xx``..``5xx``, or ``none`` when absent."""
    if not status_code:
        return NO_VALUE
    return f"{status_code // 100}xx"


def _http_status(error: BaseException) -> int | None:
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
    """
    if isinstance(
        error,
        TimeoutError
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
        ConnectionError
        | OSError
        | botocore.exceptions.EndpointConnectionError
        | botocore.exceptions.ConnectionClosedError
        | aio_pika.exceptions.AMQPConnectionError,
    ):
        return "transport_error", "connection", NO_VALUE
    if isinstance(error, sa_exc.DBAPIError):
        return "server_error", "database_error", NO_VALUE
    if isinstance(error, aio_pika.exceptions.AMQPError):
        return "server_error", "broker_error", NO_VALUE
    return "server_error", "unexpected", NO_VALUE


def record_integration(
    integration: str,
    operation: str,
    duration: float | None,
    error: BaseException | None = None,
    provider: str = NO_VALUE,
) -> None:
    """Record one integration attempt; ``duration`` is omitted when it was not measurable."""
    if error is None:
        outcome, error_type, status = "success", NO_VALUE, NO_VALUE
    else:
        outcome, error_type, status = classify_error(error)
    INTEGRATION_REQUESTS.labels(SERVICE, integration, provider, operation, outcome, status).inc()
    if duration is not None:
        INTEGRATION_DURATION.labels(SERVICE, integration, provider, operation, outcome).observe(
            duration
        )
    if error is not None:
        INTEGRATION_FAILURES.labels(
            SERVICE, integration, provider, operation, error_type, status
        ).inc()


@contextmanager
def observe_integration(
    integration: str, operation: str, provider: str = NO_VALUE
) -> Iterator[None]:
    """Measure the enclosed block as one integration attempt.

    Cancellation is re-raised without being recorded: it reflects the caller giving up,
    not the dependency failing.
    """
    started = perf_counter()
    try:
        yield
    except asyncio.CancelledError:
        raise
    except Exception as error:
        record_integration(integration, operation, perf_counter() - started, error, provider)
        raise
    record_integration(integration, operation, perf_counter() - started, provider=provider)


CONVERSION_FAILURE_CODES = (
    "unsupported_pdf",
    "no_extractable_text",
    "provider_unavailable",
    "provider_rejected_request",
    "synthesis_failed",
    "processing_timeout",
)


def initialize_conversion_series(speech_provider: str | None) -> None:
    """Expose every conversion outcome series at zero for the configured provider.

    Prometheus ``increase()`` cannot count the sample that creates a series, so without this
    the first failure of each code would be invisible to the absolute-threshold alert.
    """
    provider = speech_provider or NO_VALUE
    CONVERSIONS.labels(SERVICE, provider, "pdf_to_mp3", "success", NO_VALUE)
    for code in CONVERSION_FAILURE_CODES:
        labeled = NO_VALUE if code in _PRE_SYNTHESIS_FAILURES else provider
        CONVERSIONS.labels(SERVICE, labeled, "pdf_to_mp3", "failure", code)


def record_conversion_terminal(
    created_at: datetime, speech_provider: str | None, failure_code: str | None = None
) -> None:
    """Record the first terminal transition of an accepted conversion.

    Callers must invoke this only when the conversion actually transitions into
    ``completed`` or ``failed`` so duplicate worker callbacks are not counted twice.
    """
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)
    duration = max((datetime.now(UTC) - created_at).total_seconds(), 0.0)
    outcome = "failure" if failure_code else "success"
    provider = speech_provider or NO_VALUE
    if failure_code in _PRE_SYNTHESIS_FAILURES:
        provider = NO_VALUE
    CONVERSIONS.labels(SERVICE, provider, "pdf_to_mp3", outcome, failure_code or NO_VALUE).inc()
    CONVERSION_DURATION.labels(SERVICE, provider, "pdf_to_mp3", outcome).observe(duration)


class HttpMetricsMiddleware:
    """ASGI middleware that records request count, duration, and 5xx failures per route.

    The ``operation`` label is the matched route template (``/api/v1/conversions/{id}``),
    never the concrete path; unmatched requests use ``unmatched``. Duration ends when the
    response status is sent, so long-lived SSE streams report time-to-first-byte rather
    than stream lifetime. Requests to ``/metrics`` are not recorded.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("path") == METRICS_PATH:
            await self.app(scope, receive, send)
            return
        started = perf_counter()
        recorded = False

        def record(status_code: int) -> None:
            nonlocal recorded
            if recorded:
                return
            recorded = True
            route = scope.get("route")
            operation = getattr(route, "path", None) or "unmatched"
            labels = (SERVICE, NO_VALUE, operation, scope["method"], status_class(status_code))
            HTTP_REQUESTS.labels(*labels).inc()
            HTTP_DURATION.labels(*labels).observe(perf_counter() - started)
            if status_code >= 500:
                HTTP_FAILURES.labels(*labels).inc()

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                record(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            record(500)
            raise
