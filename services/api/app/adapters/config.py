"""API configuration loaded from environment variables."""

from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from urllib.parse import urlparse

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven API settings; secrets are excluded from ``repr``.

    Invalid or incomplete configuration does not stop the process. It is reported through
    readiness and causes public endpoints to return ``configuration_unavailable``.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_environment: str = "production"
    public_host: str | None = None
    provider_display_name: str | None = None
    privacy_policy_url: str | None = None
    text_provider: str | None = None
    text_model: str | None = None
    speech_provider: str | None = None
    speech_model: str | None = None
    speech_voice: str = "alloy"
    speech_endpoint: str | None = None
    provider_credentials_ref: str | None = None
    database_url: str | None = Field(default=None, repr=False)
    broker_url: str | None = Field(default=None, repr=False)
    object_storage_endpoint: str | None = None
    object_storage_bucket: str | None = None
    object_storage_access_key: str | None = Field(default=None, repr=False)
    object_storage_secret_key: str | None = Field(default=None, repr=False)
    object_storage_region: str = "us-east-1"
    worker_token: str | None = Field(default=None, repr=False)
    deployment_id: str = "podpost"
    max_upload_bytes: int = 20 * 1024 * 1024
    max_requests: int = 60
    max_concurrent_conversions: int = 4
    artifact_retention_seconds: int = 3600
    max_pdf_pages: int = 30

    def validation_errors(self) -> list[str]:
        """Return human-readable configuration problems; an empty list means valid."""
        required = {
            "PUBLIC_HOST": self.public_host,
            "PROVIDER_DISPLAY_NAME": self.provider_display_name,
            "PRIVACY_POLICY_URL": self.privacy_policy_url,
            "SPEECH_PROVIDER": self.speech_provider,
            "SPEECH_MODEL": self.speech_model,
            "SPEECH_ENDPOINT": self.speech_endpoint,
            "PROVIDER_CREDENTIALS_REF": self.provider_credentials_ref,
            "DATABASE_URL": self.database_url,
            "BROKER_URL": self.broker_url,
            "OBJECT_STORAGE_ENDPOINT": self.object_storage_endpoint,
            "OBJECT_STORAGE_BUCKET": self.object_storage_bucket,
            "OBJECT_STORAGE_ACCESS_KEY": self.object_storage_access_key,
            "OBJECT_STORAGE_SECRET_KEY": self.object_storage_secret_key,
            "WORKER_TOKEN": self.worker_token,
        }
        errors = [name for name, value in required.items() if not value]
        if self.speech_provider and self.speech_provider not in {
            "openai-compatible",
            "deepgram",
        }:
            errors.append("SPEECH_PROVIDER must be openai-compatible or deepgram")
        if self.speech_provider == "deepgram" and (self.text_provider or self.text_model):
            errors.append(
                "TEXT_PROVIDER and TEXT_MODEL must be unset when SPEECH_PROVIDER is deepgram"
            )
        if self.text_provider and self.text_provider != "openai-compatible":
            errors.append("TEXT_PROVIDER must be openai-compatible")
        if self.text_provider and not self.text_model:
            errors.append("TEXT_MODEL is required when TEXT_PROVIDER is configured")
        for field, url in (
            ("PRIVACY_POLICY_URL", self.privacy_policy_url),
            ("SPEECH_ENDPOINT", self.speech_endpoint),
            ("OBJECT_STORAGE_ENDPOINT", self.object_storage_endpoint),
        ):
            if url:
                parsed = urlparse(url)
                local_http = self.app_environment == "development" and parsed.hostname in {
                    "localhost",
                    "127.0.0.1",
                    "minio",
                    "podpost-object-storage",
                }
                if parsed.scheme != "https" and not local_http:
                    errors.append(f"{field} must use HTTPS")
                if not parsed.hostname:
                    errors.append(f"{field} must be a valid URL")
        if not self.public_host or any(char in self.public_host for char in "/:@ "):
            errors.append("PUBLIC_HOST must be a hostname")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", self.deployment_id):
            errors.append("DEPLOYMENT_ID must be a DNS-compatible identifier")
        for name, value in (
            ("MAX_UPLOAD_BYTES", self.max_upload_bytes),
            ("MAX_REQUESTS", self.max_requests),
            ("MAX_CONCURRENT_CONVERSIONS", self.max_concurrent_conversions),
            ("ARTIFACT_RETENTION_SECONDS", self.artifact_retention_seconds),
            ("MAX_PDF_PAGES", self.max_pdf_pages),
        ):
            if value <= 0:
                errors.append(f"{name} must be positive")
        return errors

    def config_version(self) -> str:
        """Hash the provider-affecting settings that are stamped on each queued job.

        Must match the worker's computation so jobs queued under a different configuration
        are rejected by the worker.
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

    def public_configuration(self) -> dict[str, object]:
        """Return the browser-safe configuration: upload limit, provider labels, privacy URL."""
        labels = [self.provider_display_name] if self.provider_display_name else []
        if self.text_provider and self.text_provider != self.speech_provider:
            labels.insert(0, self.text_provider)
        return {
            "max_upload_bytes": self.max_upload_bytes,
            "providers": labels,
            "privacy_policy_url": self.privacy_policy_url,
        }


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide cached settings."""
    return Settings()
