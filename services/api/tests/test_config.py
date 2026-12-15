from app.adapters.config import Settings


def test_missing_required_settings_fail_readiness():
    settings = Settings()
    errors = settings.validation_errors()
    assert "PUBLIC_HOST" in errors
    assert "DATABASE_URL" in errors
    assert "secret-test-key" not in repr(errors)


def test_valid_configuration_exposes_only_public_provider_labels():
    settings = Settings(
        public_host="podpost.example.com",
        provider_display_name="Example Speech",
        privacy_policy_url="https://example.com/privacy",
        speech_provider="openai-compatible",
        speech_model="voice-model",
        speech_endpoint="https://api.example.com/v1",
        provider_credentials_ref="podpost-provider/api-key",
        database_url="postgresql+asyncpg://user:pass@db.example.com/podpost",
        broker_url="amqp://user:pass@mq.example.com/vhost",
        object_storage_endpoint="https://storage.example.com",
        object_storage_bucket="podpost",
        object_storage_access_key="access",
        object_storage_secret_key="storage-secret",
        worker_token="worker-secret",
        deployment_id="podpost-prod",
    )
    assert settings.validation_errors() == []
    assert settings.public_configuration()["providers"] == ["Example Speech"]
    assert "podpost-provider" not in repr(settings.public_configuration())


def test_development_configuration_allows_local_s3_compatible_storage():
    settings = Settings(
        app_environment="development",
        public_host="podpost.local",
        provider_display_name="Local Speech",
        privacy_policy_url="https://example.com/privacy",
        speech_provider="openai-compatible",
        speech_model="voice-model",
        speech_endpoint="https://api.example.com/v1",
        provider_credentials_ref="podpost-provider/api-key",
        database_url="postgresql+asyncpg://user:pass@db/podpost",
        broker_url="amqp://user:pass@mq/vhost",
        object_storage_endpoint="http://podpost-object-storage:9000",
        object_storage_bucket="podpost",
        object_storage_access_key="access",
        object_storage_secret_key="storage-secret",
        worker_token="worker-secret",
    )

    assert settings.validation_errors() == []
