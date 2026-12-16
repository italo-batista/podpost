"""Worker internal listener: readiness request metrics and the /metrics endpoint."""

from __future__ import annotations

import asyncio

import pytest

from app.consumer import job_consumer
from app.observability import REGISTRY
from tests.integration.conftest import sample, worker_settings

pytestmark = pytest.mark.integration


def readiness(name: str, status_class: str) -> float:
    return sample(
        name,
        service="worker",
        provider="none",
        operation="/health/ready",
        method="GET",
        status_class=status_class,
    )


async def request(path: str) -> tuple[str, bytes]:
    server = await asyncio.start_server(job_consumer._health_client, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    async with server:
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.write(f"GET {path} HTTP/1.1\r\nHost: worker\r\nAccept: */*\r\n\r\n".encode())
        await writer.drain()
        raw = await reader.read()
        writer.close()
        await writer.wait_closed()
        # The listener records metrics after closing the connection; let it finish.
        await asyncio.sleep(0.05)
    head, _, body = raw.partition(b"\r\n\r\n")
    return head.decode().splitlines()[0], body


@pytest.fixture
def ready_settings(monkeypatch):
    monkeypatch.setattr(job_consumer, "get_settings", lambda: worker_settings())


async def test_ready_request_is_measured(monkeypatch, ready_settings):
    monkeypatch.setattr(job_consumer, "_broker_ready", True)
    before = readiness("podpost_http_requests_total", "2xx")
    before_duration = readiness("podpost_http_request_duration_seconds_count", "2xx")

    status, body = await request("/health/ready")

    assert status == "HTTP/1.1 200 OK"
    assert body == b'{"status":"ready"}'
    assert readiness("podpost_http_requests_total", "2xx") == before + 1
    assert readiness("podpost_http_request_duration_seconds_count", "2xx") == before_duration + 1


async def test_not_ready_request_is_a_server_failure(monkeypatch, ready_settings):
    monkeypatch.setattr(job_consumer, "_broker_ready", False)
    before = readiness("podpost_http_failures_total", "5xx")

    status, body = await request("/health/ready")

    assert status == "HTTP/1.1 503 Service Unavailable"
    assert body == b'{"status":"not_ready"}'
    assert readiness("podpost_http_failures_total", "5xx") == before + 1


async def test_metrics_endpoint_is_exposed_and_not_counted(ready_settings):
    status, body = await request("/metrics")

    assert status == "HTTP/1.1 200 OK"
    assert b"# TYPE podpost_http_requests_total counter" in body
    assert b"# TYPE podpost_integration_requests_total counter" in body
    assert (
        sample(
            "podpost_http_requests_total",
            service="worker",
            provider="none",
            operation="/metrics",
            method="GET",
            status_class="2xx",
        )
        == 0
    )


async def test_unknown_path_is_404_with_bounded_label(ready_settings):
    before = sample(
        "podpost_http_requests_total",
        service="worker",
        provider="none",
        operation="unmatched",
        method="GET",
        status_class="4xx",
    )

    status, _ = await request("/secret/path/123")

    assert status == "HTTP/1.1 404 Not Found"
    assert (
        sample(
            "podpost_http_requests_total",
            service="worker",
            provider="none",
            operation="unmatched",
            method="GET",
            status_class="4xx",
        )
        == before + 1
    )


async def test_tcp_probe_connection_is_not_recorded(ready_settings):
    def total() -> float:
        return sum(
            metric.value
            for family in REGISTRY.collect()
            if family.name == "podpost_http_requests"
            for metric in family.samples
            if metric.name.endswith("_total")
        )

    before = total()
    server = await asyncio.start_server(job_consumer._health_client, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    async with server:
        _reader, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.close()
        await writer.wait_closed()
        await asyncio.sleep(0.05)

    assert total() == before
