import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[4]
CHART = ROOT / "deploy/helm/podpost"


def render_release(release: str, host: str, model: str) -> list[dict]:
    result = subprocess.run(
        [
            "helm",
            "template",
            release,
            str(CHART),
            "--namespace",
            release,
            "--set",
            f"publicHost={host}",
            "--set",
            f"speechModel={model}",
            "--set",
            f"objectStorage.bucket={release}-objects",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return list(yaml.safe_load_all(result.stdout))


def resource(manifests: list[dict], kind: str, name: str) -> dict:
    return next(
        item
        for item in manifests
        if item and item["kind"] == kind and item["metadata"]["name"] == name
    )


def test_helm_releases_keep_runtime_configuration_and_readiness_independent():
    if shutil.which("helm") is None:
        pytest.skip("Helm validation runs in the contract/deploy CI job.")
    first = render_release("podpost-one", "one.example.com", "speech-one")
    second = render_release("podpost-two", "two.example.com", "speech-two")

    first_config = resource(first, "ConfigMap", "podpost-config")["data"]
    second_config = resource(second, "ConfigMap", "podpost-config")["data"]
    assert first_config["DEPLOYMENT_ID"] == "podpost-one"
    assert second_config["DEPLOYMENT_ID"] == "podpost-two"
    assert first_config["PUBLIC_HOST"] == "one.example.com"
    assert second_config["PUBLIC_HOST"] == "two.example.com"
    assert first_config["SPEECH_MODEL"] == "speech-one"
    assert second_config["SPEECH_MODEL"] == "speech-two"
    assert first_config["OBJECT_STORAGE_BUCKET"] == "podpost-one-objects"
    assert second_config["OBJECT_STORAGE_BUCKET"] == "podpost-two-objects"

    for manifests, release in ((first, "podpost-one"), (second, "podpost-two")):
        for component in ("api", "worker", "web"):
            deployment = resource(manifests, "Deployment", f"podpost-{component}")
            assert deployment["metadata"]["labels"]["app.kubernetes.io/instance"] == release
        api = resource(manifests, "Deployment", "podpost-api")
        worker = resource(manifests, "Deployment", "podpost-worker")
        assert (
            api["spec"]["template"]["spec"]["containers"][0]["readinessProbe"]["httpGet"]["path"]
            == "/health/ready"
        )
        assert (
            worker["spec"]["template"]["spec"]["containers"][0]["readinessProbe"]["httpGet"]["path"]
            == "/health/ready"
        )
