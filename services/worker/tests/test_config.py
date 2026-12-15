import pytest

from app.config import WorkerSettings


def configured_settings(**overrides):
    values = {
        "deployment_id": "podpost-test",
        "broker_url": "amqp://user:pass@localhost/",
        "worker_token": "worker-secret",
        "internal_api_url": "http://podpost-api:8000",
        "object_storage_endpoint": "http://minio:9000",
        "object_storage_bucket": "podpost",
        "object_storage_access_key": "access",
        "object_storage_secret_key": "storage-secret",
        "speech_provider": "openai-compatible",
        "speech_model": "voice-model",
        "speech_endpoint": "https://api.example.com/v1",
        "speech_provider_api_key": "provider-secret",
    }
    values.update(overrides)
    return WorkerSettings(**values)


@pytest.mark.parametrize("provider", ["openai-compatible", "deepgram"])
def test_supported_speech_providers_are_valid(provider):
    assert configured_settings(speech_provider=provider).validation_errors() == []


def test_unknown_provider_and_deepgram_text_preparation_are_rejected():
    unknown_provider = configured_settings(speech_provider="unsupported")
    assert any("SPEECH_PROVIDER" in error for error in unknown_provider.validation_errors())

    incompatible = configured_settings(
        speech_provider="deepgram",
        text_provider="openai-compatible",
        text_model="text-model",
    )
    assert any("TEXT_PROVIDER" in error for error in incompatible.validation_errors())


def test_provider_key_is_required_and_excluded_from_config_version():
    missing_key = configured_settings(speech_provider_api_key=None)
    assert "SPEECH_PROVIDER_API_KEY" in missing_key.validation_errors()

    first = configured_settings(speech_provider_api_key="first-secret")
    second = configured_settings(speech_provider_api_key="second-secret")
    assert first.config_version() == second.config_version()
