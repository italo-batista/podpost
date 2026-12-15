from __future__ import annotations

import hashlib

from fastapi.testclient import TestClient

from app.adapters.config import Settings
from app.main import app
from tests.test_upload_validation import text_pdf


class FakeStorage:
    def __init__(self, settings):
        self.settings = settings
        self.objects = {}

    def object_key(self, conversion_id: str, kind: str) -> str:
        return f"{self.settings.deployment_id}/{conversion_id}/{kind}"

    async def put(self, key: str, body: bytes, content_type: str) -> str:
        self.objects[key] = (body, content_type, {})
        return key

    async def delete(self, key: str) -> None:
        self.objects.pop(key, None)

    async def read(self, key: str) -> bytes:
        return self.objects[key][0]

    async def head(self, key: str) -> dict:
        body, content_type, metadata = self.objects[key]
        return {
            "ContentLength": len(body),
            "ContentType": content_type,
            "Metadata": metadata,
        }


class FakeBroker:
    def __init__(self):
        self.jobs = []

    async def publish(self, job: dict) -> None:
        self.jobs.append(job)

    async def close(self) -> None:
        return None


def valid_settings() -> Settings:
    return Settings(
        app_environment="development",
        public_host="podpost.local",
        provider_display_name="Example Voice",
        privacy_policy_url="https://example.com/privacy",
        speech_provider="openai-compatible",
        speech_model="voice-model",
        speech_endpoint="https://api.example.com/v1",
        provider_credentials_ref="podpost-provider/api-key",
        database_url="sqlite+aiosqlite://",
        broker_url="amqp://user:pass@localhost/",
        object_storage_endpoint="https://storage.example.com",
        object_storage_bucket="podpost",
        object_storage_access_key="access",
        object_storage_secret_key="storage-secret",
        worker_token="worker-secret",
        deployment_id="podpost-test",
    )


def test_upload_validates_before_publishing_and_returns_capability(monkeypatch):
    settings = valid_settings()
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    with TestClient(app) as client:
        app.state.storage = FakeStorage(settings)
        app.state.broker = FakeBroker()
        response = client.post(
            "/api/v1/conversions",
            files={"file": ("sample.pdf", text_pdf(), "application/pdf")},
        )
        assert response.status_code == 202, response.text
        result = response.json()
        assert result["state"] == "queued"
        assert result["audio_url"] is None
        assert len(app.state.broker.jobs) == 1
        assert b"Hello PodPost" not in app.state.broker.jobs[0].__repr__().encode()
        assert response.headers["cache-control"] == "no-store"

        conversion_id = result["id"]
        before_complete = client.get(f"/api/v1/conversions/{conversion_id}/audio")
        assert before_complete.status_code == 409
        assert before_complete.json()["code"] == "conversion_not_complete"

        headers = {"Authorization": "Bearer worker-secret"}
        progress = client.post(
            f"/internal/v1/conversions/{conversion_id}/progress",
            headers=headers,
            json={"stage": "synthesizing_audio", "progress_percent": 100},
        )
        assert progress.status_code == 204
        audio = b"ID3fake-mp3-content"
        audio_key = f"podpost-test/{conversion_id}/podpost_audio"
        checksum = hashlib.sha256(audio).hexdigest()
        app.state.storage.objects[audio_key] = (
            audio,
            "audio/mpeg",
            {"sha256": checksum},
        )
        completed = client.post(
            f"/internal/v1/conversions/{conversion_id}/complete",
            headers=headers,
            json={
                "object_ref": audio_key,
                "media_type": "audio/mpeg",
                "size_bytes": len(audio),
                "checksum": checksum,
            },
        )
        assert completed.status_code == 204
        download = client.get(f"/api/v1/conversions/{conversion_id}/audio")
        assert download.status_code == 200
        assert download.content == audio
        assert download.headers["content-type"] == "audio/mpeg"

        failed_conversion = client.post(
            "/api/v1/conversions",
            files={"file": ("sample.pdf", text_pdf(), "application/pdf")},
        ).json()
        failed_id = failed_conversion["id"]
        failed = client.post(
            f"/internal/v1/conversions/{failed_id}/fail",
            headers=headers,
            json={"code": "provider_unavailable"},
        )
        assert failed.status_code == 204
        assert all(failed_id not in key for key in app.state.storage.objects)
        failed_status = client.get(f"/api/v1/conversions/{failed_id}").json()
        assert failed_status["state"] == "failed"
        assert failed_status["failure"]["code"] == "provider_unavailable"
        assert "temporariamente indisponível" in failed_status["failure"]["message"]
        assert "provider-secret" not in repr(failed_status)
        assert "internal details" not in repr(failed_status)

        jobs_before_rejected_upload = len(app.state.broker.jobs)
        rejected = client.post(
            "/api/v1/conversions",
            files={"file": ("not.pdf", b"not a PDF", "application/pdf")},
        )
        assert rejected.status_code == 415
        assert len(app.state.broker.jobs) == jobs_before_rejected_upload


def test_worker_callback_requires_bearer_authentication(monkeypatch):
    settings = valid_settings()
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    with TestClient(app) as client:
        response = client.post(
            f"/internal/v1/conversions/{'x' * 40}/progress",
            headers={"Authorization": "Basic worker-secret"},
            json={"stage": "processing"},
        )
        assert response.status_code == 401
        assert "worker-secret" not in response.text
