"""Worker entry point: RabbitMQ job consumption plus the internal HTTP listener.

The listener on port 8001 serves ``GET /health/ready`` for Kubernetes probes and
``GET /metrics`` for Prometheus. Both are internal-only; neither is routed by the public
web proxy or Gateway. Readiness requests are recorded in the HTTP metrics, metric scrapes
are not.
"""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import suppress
from time import perf_counter

import aio_pika

from app.config import get_settings
from app.logging import configure_logging
from app.observability import generate_latest, observe_integration, record_http_request
from app.pipeline.convert import convert_job

logger = logging.getLogger(__name__)
_broker_ready = False

READINESS_PATH = "/health/ready"
METRICS_PATH = "/metrics"
_MAX_HEADER_LINES = 100


def _response(status: str, content_type: str, payload: bytes) -> bytes:
    return (
        f"HTTP/1.1 {status}\r\nContent-Type: {content_type}\r\n"
        f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n".encode()
        + payload
    )


def _route(method: str, path: str) -> tuple[int, str, str, bytes]:
    """Return ``(status_code, status_line, content_type, body)`` for a request."""
    if method != "GET":
        return 405, "405 Method Not Allowed", "application/json", b'{"status":"not_allowed"}'
    if path == METRICS_PATH:
        body, content_type = generate_latest()
        return 200, "200 OK", content_type, body
    if path == READINESS_PATH:
        ready = _broker_ready and not get_settings().validation_errors()
        if ready:
            return 200, "200 OK", "application/json", b'{"status":"ready"}'
        return 503, "503 Service Unavailable", "application/json", b'{"status":"not_ready"}'
    return 404, "404 Not Found", "application/json", b'{"status":"not_found"}'


async def _health_client(reader, writer) -> None:
    """Serve one request on the internal listener, then close the connection."""
    started = perf_counter()
    request_line = (await reader.readline()).decode("latin-1").split()
    if not request_line:
        # TCP liveness probes connect and close without sending a request; they are not
        # HTTP requests and are neither answered nor recorded.
        writer.close()
        with suppress(ConnectionError):
            await writer.wait_closed()
        return
    # Drain headers so closing the socket does not reset the connection before the client
    # reads the response.
    for _ in range(_MAX_HEADER_LINES):
        if (await reader.readline()) in (b"\r\n", b"\n", b""):
            break
    method = request_line[0]
    path = request_line[1].split("?", 1)[0] if len(request_line) > 1 else ""
    status_code, status, content_type, payload = _route(method, path)
    writer.write(_response(status, content_type, payload))
    await writer.drain()
    writer.close()
    with suppress(ConnectionError):
        await writer.wait_closed()
    if path != METRICS_PATH:
        operation = READINESS_PATH if path == READINESS_PATH else "unmatched"
        method_label = method if method in {"GET", "HEAD", "POST", "PUT", "DELETE"} else "OTHER"
        record_http_request(operation, method_label, status_code, perf_counter() - started)


async def _process(settings, message) -> None:
    """Process one delivery, measured as a ``rabbitmq`` / ``consume_job`` attempt.

    Malformed messages are discarded (acknowledged) and recorded as ``invalid_response``;
    any other failure propagates so the message is requeued.
    """
    try:
        with observe_integration("rabbitmq", "consume_job"):
            job = json.loads(message.body)
            await convert_job(settings, job)
    except (json.JSONDecodeError, TypeError, ValueError):
        logger.warning("Discarded an invalid conversion job")


async def main() -> None:
    """Validate configuration, connect to RabbitMQ, and consume jobs one at a time."""
    global _broker_ready
    settings = get_settings()
    errors = settings.validation_errors()
    if errors:
        raise RuntimeError(f"Invalid worker configuration: {', '.join(errors)}")
    with observe_integration("rabbitmq", "connect"):
        connection = await aio_pika.connect_robust(settings.broker_url)
    async with connection:
        _broker_ready = True
        server = await asyncio.start_server(_health_client, "0.0.0.0", 8001)
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)
        queue = await channel.declare_queue(
            f"podpost.{settings.deployment_id}.conversions", durable=True
        )
        try:
            async with server, queue.iterator() as messages:
                async for message in messages:
                    async with message.process(requeue=True):
                        await _process(settings, message)
        finally:
            _broker_ready = False


if __name__ == "__main__":
    configure_logging()
    asyncio.run(main())
