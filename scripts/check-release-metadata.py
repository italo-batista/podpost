#!/usr/bin/env python3
"""Verify that release-facing component and deployment metadata match VERSION."""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fail(message: str) -> None:
    print(f"Release metadata error: {message}", file=sys.stderr)
    raise SystemExit(1)


version = (ROOT / "VERSION").read_text().strip()
if not re.fullmatch(r"\d+\.\d+\.\d+", version):
    fail(f"VERSION must contain a SemVer release number, got {version!r}")

changelog = (ROOT / "CHANGELOG.md").read_text()
if f"## [{version}]" not in changelog:
    fail(f"CHANGELOG.md has no release heading for {version}")

for manifest in ("services/api/pyproject.toml", "services/worker/pyproject.toml"):
    with (ROOT / manifest).open("rb") as file:
        package_version = tomllib.load(file)["project"]["version"]
    if package_version != version:
        fail(f"{manifest} declares {package_version}, expected {version}")

web_package = json.loads((ROOT / "apps/web/package.json").read_text())
web_lock = json.loads((ROOT / "apps/web/package-lock.json").read_text())
if web_package["version"] != version:
    fail(f"apps/web/package.json declares {web_package['version']}, expected {version}")
if web_lock["version"] != version or web_lock["packages"][""]["version"] != version:
    fail(f"apps/web/package-lock.json root package version does not match {version}")

chart = (ROOT / "deploy/helm/podpost/Chart.yaml").read_text()
chart_version = re.search(r"^version:\s*(\S+)\s*$", chart, re.MULTILINE)
app_version = re.search(r'^appVersion:\s*"?([^"\s]+)"?\s*$', chart, re.MULTILINE)
if chart_version is None or chart_version.group(1) != version:
    fail(f"Helm Chart.yaml version must match {version}")
if app_version is None or app_version.group(1) != version:
    fail(f"Helm Chart.yaml appVersion must match {version}")

values = (ROOT / "deploy/helm/podpost/values.yaml").read_text()
image_tags = re.findall(r'^\s+tag:\s*"([^"]+)"\s*$', values, re.MULTILINE)
expected_image_tag = f"v{version}"
if len(image_tags) != 3 or any(tag != expected_image_tag for tag in image_tags):
    fail(f"Helm defaults must define three service image tags matching {expected_image_tag}")

print(f"Release metadata is consistent at {version}.")
