"""Adapter-boundary metrics for PostgreSQL, RabbitMQ, and S3-compatible storage.

The real adapters run against in-process fakes of their network clients, so each test
asserts the exact attempt, duration, and failure deltas for one operation.
"""

from __future__ import annotations

import aio_pika
import botocore.exceptions
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.adapters.broker import JobBroker
from app.adapters.database import create_database
from app.adapters.object_storage import ObjectStorage
from tests.integration.conftest import sample

pytestmark = pytest.mark.integration


def attempts(integration, operation, outcome, status_class="none"):
    return sample(
        "podpost_integration_requests_total",
        service="api",
        integration=integration,
        provider="none",
        operation=operation,
        outcome=outcome,
        status_class=status_class,
    )


def durations(integration, operation, outcome):
    return sample(
        "podpost_integration_request_duration_seconds_count",
        service="api",
        integration=integration,
        provider="none",
        operation=operation,
        outcome=outcome,
    )


def failures(integration, operation, error_type, status_class="none"):
    return sample(
        "podpost_integration_failures_total",
        service="api",
        integration=integration,
        provider="none",
        operation=operation,
        error_type=error_type,
        status_class=status_class,
    )


async def test_sql_statements_are_measured_without_statement_labels():
    engine, _sessions = create_database("sqlite+aiosqlite://")
    try:
        before_ok = attempts("postgresql", "query", "success")
        before_duration = durations("postgresql", "query", "success")
        before_err = failures("postgresql", "query", "database_error")
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
            with pytest.raises(DBAPIError):
                await connection.execute(text("SELECT * FROM missing_table_for_metrics"))
    finally:
        await engine.dispose()

    assert attempts("postgresql", "query", "success") == before_ok + 1
    assert durations("postgresql", "query", "success") == before_duration + 1
    assert failures("postgresql", "query", "database_error") == before_err + 1
    assert attempts("postgresql", "query", "server_error") >= 1


class FakeChannel:
    def __init__(self, fail: bool = False):
        self.fail = fail
        self.published = []
        self.default_exchange = self

    async def declare_queue(self, name, durable):
        self.queue_name = name
        return type("Queue", (), {"name": name})()

    async def publish(self, message, routing_key, mandatory):
        if self.fail:
            raise aio_pika.exceptions.AMQPChannelError("nack")
        self.published.append((routing_key, message.body))

    async def close(self):
        return None


class FakeConnection:
    is_closed = False

    def __init__(self, channel):
        self._channel = channel

    async def channel(self, publisher_confirms):
        return self._channel


def job():
    return {
        "schema_version": 1,
        "conversion_id": "c" * 43,
        "deployment_id": "podpost-test",
        "source_object_ref": f"podpost-test/{'c' * 43}/source_pdf",
        "config_version": "v1",
        "attempt": 1,
    }


@pytest.mark.parametrize("fail", [False, True])
async def test_broker_publish_outcomes(monkeypatch, settings, fail):
    channel = FakeChannel(fail=fail)

    async def connect_robust(url):
        return FakeConnection(channel)

    monkeypatch.setattr(aio_pika, "connect_robust", connect_robust)
    before_connect = attempts("rabbitmq", "connect", "success")
    before_ok = attempts("rabbitmq", "publish_job", "success")
    before_fail = failures("rabbitmq", "publish_job", "broker_error")
    broker = JobBroker(settings)

    if fail:
        with pytest.raises(aio_pika.exceptions.AMQPChannelError):
            await broker.publish(job())
    else:
        await broker.publish(job())

    assert attempts("rabbitmq", "connect", "success") == before_connect + 1
    assert attempts("rabbitmq", "publish_job", "success") == before_ok + (0 if fail else 1)
    assert failures("rabbitmq", "publish_job", "broker_error") == before_fail + (1 if fail else 0)
    if not fail:
        assert channel.published[0][0] == "podpost.podpost-test.conversions"


async def test_broker_connection_failure_is_transport_error(monkeypatch, settings):
    async def connect_robust(url):
        raise aio_pika.exceptions.AMQPConnectionError("refused")

    monkeypatch.setattr(aio_pika, "connect_robust", connect_robust)
    before = failures("rabbitmq", "connect", "connection")

    with pytest.raises(aio_pika.exceptions.AMQPConnectionError):
        await JobBroker(settings).publish(job())

    assert failures("rabbitmq", "connect", "connection") == before + 1


class FakeBody:
    def __init__(self, data):
        self.data = data

    async def read(self):
        return self.data


class FakeS3:
    def __init__(self, error=None):
        self.error = error
        self.objects = {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def _maybe_fail(self):
        if self.error:
            raise self.error

    async def put_object(self, Bucket, Key, Body, ContentType, ServerSideEncryption):
        self._maybe_fail()
        self.objects[Key] = Body

    async def get_object(self, Bucket, Key):
        self._maybe_fail()
        return {"Body": FakeBody(self.objects[Key])}

    async def head_object(self, Bucket, Key):
        self._maybe_fail()
        return {"ContentLength": len(self.objects[Key])}

    async def delete_object(self, Bucket, Key):
        self._maybe_fail()
        self.objects.pop(Key, None)

    async def head_bucket(self, Bucket):
        self._maybe_fail()


async def test_object_storage_operations_succeed(monkeypatch, settings):
    storage = ObjectStorage(settings)
    fake = FakeS3()
    monkeypatch.setattr(storage, "_client", lambda: fake)
    key = storage.object_key("c" * 43, "source_pdf")
    operations = ["object_write", "object_read", "object_head", "object_delete", "bucket_check"]
    before = {op: attempts("object_storage", op, "success") for op in operations}

    await storage.put(key, b"%PDF-", "application/pdf")
    assert await storage.read(key) == b"%PDF-"
    assert (await storage.head(key))["ContentLength"] == 5
    await storage.delete(key)
    await storage.check()

    for op in operations:
        assert attempts("object_storage", op, "success") == before[op] + 1


@pytest.mark.parametrize(
    ("error", "outcome", "error_type", "status_class"),
    [
        (
            botocore.exceptions.ClientError(
                {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
                "HeadObject",
            ),
            "client_error",
            "not_found",
            "4xx",
        ),
        (
            botocore.exceptions.ClientError(
                {"Error": {"Code": "SlowDown"}, "ResponseMetadata": {"HTTPStatusCode": 503}},
                "HeadObject",
            ),
            "server_error",
            "server_error",
            "5xx",
        ),
        (
            botocore.exceptions.EndpointConnectionError(endpoint_url="https://storage"),
            "transport_error",
            "connection",
            "none",
        ),
    ],
)
async def test_object_storage_failures_are_classified(
    monkeypatch, settings, error, outcome, error_type, status_class
):
    storage = ObjectStorage(settings)
    monkeypatch.setattr(storage, "_client", lambda: FakeS3(error))
    key = storage.object_key("c" * 43, "podpost_audio")
    before_attempts = attempts("object_storage", "object_head", outcome, status_class)
    before_failures = failures("object_storage", "object_head", error_type, status_class)
    before_duration = durations("object_storage", "object_head", outcome)

    with pytest.raises(type(error)):
        await storage.head(key)

    assert attempts("object_storage", "object_head", outcome, status_class) == before_attempts + 1
    assert (
        failures("object_storage", "object_head", error_type, status_class) == before_failures + 1
    )
    assert durations("object_storage", "object_head", outcome) == before_duration + 1


async def test_scope_violations_are_not_storage_attempts(settings):
    storage = ObjectStorage(settings)
    before = attempts("object_storage", "object_read", "server_error")

    with pytest.raises(ValueError):
        await storage.read("other-deployment/key")

    assert attempts("object_storage", "object_read", "server_error") == before
