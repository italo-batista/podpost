"""Worker RabbitMQ consumption and object-storage metrics at their adapter boundaries."""

from __future__ import annotations

import json

import botocore.exceptions
import httpx
import pytest

from app import integrations
from app.consumer import job_consumer
from tests.integration.conftest import sample, worker_settings

pytestmark = pytest.mark.integration


def attempts(integration, operation, outcome, status_class="none"):
    return sample(
        "podpost_integration_requests_total",
        service="worker",
        integration=integration,
        provider="none",
        operation=operation,
        outcome=outcome,
        status_class=status_class,
    )


def failures(integration, operation, error_type, status_class="none"):
    return sample(
        "podpost_integration_failures_total",
        service="worker",
        integration=integration,
        provider="none",
        operation=operation,
        error_type=error_type,
        status_class=status_class,
    )


class Message:
    def __init__(self, body: bytes):
        self.body = body


async def test_consumed_job_success(monkeypatch):
    processed = []

    async def convert_job(settings, job):
        processed.append(job)

    monkeypatch.setattr(job_consumer, "convert_job", convert_job)
    before = attempts("rabbitmq", "consume_job", "success")

    await job_consumer._process(worker_settings(), Message(json.dumps({"id": 1}).encode()))

    assert processed == [{"id": 1}]
    assert attempts("rabbitmq", "consume_job", "success") == before + 1


async def test_malformed_job_is_discarded_and_recorded(monkeypatch):
    before = failures("rabbitmq", "consume_job", "invalid_response")

    await job_consumer._process(worker_settings(), Message(b"{not json"))

    assert failures("rabbitmq", "consume_job", "invalid_response") == before + 1


async def test_processing_failure_propagates_for_requeue(monkeypatch):
    async def convert_job(settings, job):
        raise httpx.ConnectError("callback unreachable")

    monkeypatch.setattr(job_consumer, "convert_job", convert_job)
    before = failures("rabbitmq", "consume_job", "connection")

    with pytest.raises(httpx.ConnectError):
        await job_consumer._process(worker_settings(), Message(b"{}"))

    assert failures("rabbitmq", "consume_job", "connection") == before + 1


class FakeBody:
    async def read(self):
        return b"%PDF-"


class FakeS3:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def _call(self, name, **kwargs):
        self.calls.append((name, kwargs))
        if self.error:
            raise self.error

    async def get_object(self, **kwargs):
        self._call("get_object", **kwargs)
        return {"Body": FakeBody()}

    async def put_object(self, **kwargs):
        self._call("put_object", **kwargs)

    async def delete_object(self, **kwargs):
        self._call("delete_object", **kwargs)


async def test_storage_operations_succeed(monkeypatch):
    fake = FakeS3()
    monkeypatch.setattr(integrations, "_client", lambda settings: fake)
    settings = worker_settings()
    operations = ["object_read", "object_write", "object_delete"]
    before = {op: attempts("object_storage", op, "success") for op in operations}

    assert await integrations.download_object(settings, "podpost-test/c/source_pdf") == b"%PDF-"
    await integrations.upload_audio(settings, "podpost-test/c/podpost_audio", b"ID3")
    await integrations.delete_object(settings, "podpost-test/c/podpost_audio")

    for op in operations:
        assert attempts("object_storage", op, "success") == before[op] + 1
    put = dict(fake.calls)["put_object"]
    assert put["ContentType"] == "audio/mpeg"
    assert put["ServerSideEncryption"] == "AES256"
    assert len(put["Metadata"]["sha256"]) == 64


@pytest.mark.parametrize(
    ("error", "outcome", "error_type", "status_class"),
    [
        (
            botocore.exceptions.ClientError(
                {"Error": {"Code": "AccessDenied"}, "ResponseMetadata": {"HTTPStatusCode": 403}},
                "GetObject",
            ),
            "client_error",
            "authentication",
            "4xx",
        ),
        (
            botocore.exceptions.ReadTimeoutError(endpoint_url="http://minio:9000"),
            "timeout",
            "timeout",
            "none",
        ),
    ],
)
async def test_storage_failures_are_classified(
    monkeypatch, error, outcome, error_type, status_class
):
    monkeypatch.setattr(integrations, "_client", lambda settings: FakeS3(error))
    before_attempts = attempts("object_storage", "object_read", outcome, status_class)
    before_failures = failures("object_storage", "object_read", error_type, status_class)

    with pytest.raises(type(error)):
        await integrations.download_object(worker_settings(), "podpost-test/c/source_pdf")

    assert attempts("object_storage", "object_read", outcome, status_class) == before_attempts + 1
    assert (
        failures("object_storage", "object_read", error_type, status_class) == before_failures + 1
    )
