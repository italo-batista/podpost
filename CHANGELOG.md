# Changelog

## [0.3.0] - 2026-12-15

### Added

- Prometheus metrics for every API route, the worker readiness endpoint, PostgreSQL,
  RabbitMQ, object storage, speech/text provider attempts, and end-to-end conversions,
  served on internal-only `/metrics` endpoints.
- Local Prometheus/Grafana stack (Docker Compose) with a provisioned dashboard, alert rules
  for API, dependency, provider, and conversion failures, and ntfy.sh notifications.
- Failure-alert runbook and an offline alert smoke test (`scripts/test-alert.sh`).
- Offline API and worker integration suites (`scripts/test-integration.sh`) run in CI
  without provider credentials.
- `scripts/format.sh` and `scripts/lint-fix.sh`; architecture overviews per release.

### Changed

- CI runs unit and integration tests as separate jobs and validates observability
  configuration; tagged releases publish only after the full CI workflow passes.

## [0.2.0] - 2026-12-15

### Added

- Deployment-selected Deepgram text-to-speech alongside the existing OpenAI-compatible provider.
- Provider disclosure before PDF upload and consistent MP3 conversion failures.

### Changed

- Reject Deepgram deployments that enable the existing optional text-preparation step.

## [0.1.0] - 2026-12-14

### Added

- Initial PodPost application, API, worker, and Kubernetes deployment.
