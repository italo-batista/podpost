"""Shared helpers for API integration tests.

These tests run the real FastAPI app, SQLAlchemy engine (SQLite in-memory stand-in for
PostgreSQL), and adapter code. Only network boundaries (S3 client, AMQP connection) are
replaced with in-process fakes; no external service is contacted.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.observability import REGISTRY
from tests.test_conversion_api import FakeBroker, FakeStorage, valid_settings


def sample(name: str, **labels: str) -> float:
    """Current value of one metric sample, or 0 when the series does not exist yet."""
    return REGISTRY.get_sample_value(name, labels) or 0.0


@pytest.fixture
def settings():
    return valid_settings()


@pytest.fixture
def client(monkeypatch, settings):
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    with TestClient(app) as test_client:
        app.state.storage = FakeStorage(settings)
        app.state.broker = FakeBroker()
        yield test_client
