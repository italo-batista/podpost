import json
from pathlib import Path

from jsonschema import Draft202012Validator
from openapi_spec_validator import validate
from yaml import safe_load

ROOT = Path(__file__).resolve().parents[3]


def test_openapi_contract_is_valid():
    spec = safe_load((ROOT / "contracts/openapi.yaml").read_text())
    validate(spec)


def test_conversion_job_schema_is_valid_and_matches_feature_contract():
    root_schema = json.loads((ROOT / "contracts/conversion-job.schema.json").read_text())
    feature_schema = json.loads(
        (ROOT / "specs/001-podpost/contracts/conversion-job.schema.json").read_text()
    )
    Draft202012Validator.check_schema(root_schema)
    assert root_schema == feature_schema


def test_helm_values_schema_is_valid_json_schema():
    schema = json.loads((ROOT / "deploy/helm/podpost/values.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
