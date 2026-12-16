"""Worker configuration loaded from environment variables."""

from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from urllib.parse import urlparse

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    """Environment-driven worker settings; secrets are excluded from ``repr``.

    ``text_provider`` enables optional narration text preparation through the
    OpenAI-compatible endpoint and therefore cannot be combined with Deepgram.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_environment: str = "production"
    deployment_id: str = "podpost"
    broker_url: str | None = Field(default=None, repr=False)
    worker_token: str | None = Field(default=None, repr=False)
    internal_api_url: str | None = None
    object_storage_endpoint: str | None = None
    object_storage_bucket: str | None = None
    object_storage_access_key: str | None = Field(default=None, repr=False)
    object_storage_secret_key: str | None = Field(default=None, repr=False)
    object_storage_region: str = "us-east-1"
    text_provider: str | None = None
    text_model: str | None = None
    speech_provider: str | None = None
    speech_model: str | None = None
    speech_voice: str = "alloy"
    speech_endpoint: str | None = None
    speech_provider_api_key: str | None = Field(default=None, repr=False)
    max_pdf_pages: int = 30
    max_attempts: int = 3

    def validation_errors(self) -> list[str]:
        """Return human-readable configuration problems; an empty list means valid."""
        required = {
            "BROKER_URL": self.broker_url,
            "WORKER_TOKEN": self.worker_token,
            "INTERNAL_API_URL": self.internal_api_url,
            "OBJECT_STORAGE_ENDPOINT": self.object_storage_endpoint,
            "OBJECT_STORAGE_BUCKET": self.object_storage_bucket,
            "OBJECT_STORAGE_ACCESS_KEY": self.object_storage_access_key,
            "OBJECT_STORAGE_SECRET_KEY": self.object_storage_secret_key,
            "SPEECH_PROVIDER": self.speech_provider,
            "SPEECH_MODEL": self.speech_model,
            "SPEECH_ENDPOINT": self.speech_endpoint,
            "SPEECH_PROVIDER_API_KEY": self.speech_provider_api_key,
        }
        errors = [name for name, value in required.items() if not value]
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", self.deployment_id):
            errors.append("DEPLOYMENT_ID must be a DNS-compatible identifier")
        if self.speech_provider and self.speech_provider not in {
            "openai-compatible",
            "deepgram",
        }:
            errors.append("SPEECH_PROVIDER must be openai-compatible or deepgram")
        if self.speech_provider == "deepgram" and (self.text_provider or self.text_model):
            errors.append(
                "TEXT_PROVIDER and TEXT_MODEL must be unset when SPEECH_PROVIDER is deepgram"
            )
        if self.text_provider and (
            self.text_provider != "openai-compatible" or not self.text_model
        ):
            errors.append("TEXT_PROVIDER requires a supported provider and TEXT_MODEL")
        if self.speech_endpoint:
            parsed = urlparse(self.speech_endpoint)
            local_http = self.app_environment == "development" and parsed.hostname in {
                "localhost",
                "127.0.0.1",
                "minio",
                "podpost-object-storage",
            }
            if parsed.scheme != "https" and not local_http:
                errors.append("SPEECH_ENDPOINT must use HTTPS")
            if not parsed.hostname:
                errors.append("SPEECH_ENDPOINT must be a valid URL")
        if self.max_pdf_pages <= 0 or self.max_attempts not in range(1, 4):
            errors.append("MAX_PDF_PAGES and MAX_ATTEMPTS must be positive and attempts at most 3")
        return errors

    def config_version(self) -> str:
        """Hash the provider-affecting settings.

        Must match the API's computation so jobs queued under a different provider
        configuration are rejected rather than processed with the wrong settings.
        """
        snapshot = {
            "deployment_id": self.deployment_id,
            "text_provider": self.text_provider,
            "text_model": self.text_model,
            "speech_provider": self.speech_provider,
            "speech_model": self.speech_model,
            "speech_voice": self.speech_voice,
            "speech_endpoint": self.speech_endpoint,
        }
        encoded = json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()[:32]


@lru_cache
def get_settings() -> WorkerSettings:
    """Return the process-wide cached settings."""
    return WorkerSettings()
