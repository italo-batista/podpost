# Quickstart: PDF Audiobook

**Purpose**: Validate an independently configured deployment from a local Kubernetes cluster through browser download of a generated audiobook.

> This is the planned local validation workflow. The application and deployment files are not implemented yet; command names and chart values become executable as their corresponding tasks are completed.

## Prerequisites

- Docker-compatible container runtime
- `kind`, `kubectl`, and Helm
- A Kubernetes Gateway API controller installed in the local cluster
- Credentials for a supported speech provider (and optional text-preparation provider)
- A local, ignored configuration file for secrets; never commit provider keys or populated secret values

## Start the local deployment

1. Create a local cluster and install its Gateway API controller using the repository's documented setup command.
2. Build the versioned web, API, and worker images and load them into the local cluster.
3. Create a namespace and a release-specific database, broker virtual host, and private object-storage scope. Supply secrets using the local secret-management instructions.
4. Install the Helm release with a unique local hostname, supported provider/model settings, upload/concurrency limits, and a privacy-policy URL.
5. Wait for all application readiness checks to pass, then resolve the local hostname to the cluster's Gateway address.

## Validate the primary conversion

1. Open the configured hostname in a browser. Confirm the page shows the provider disclosure, privacy policy, file limit, and accessible PDF selection control.
2. Drag a small text-based PDF onto the drop area. Confirm the selected file and upload/conversion state appear without a page reload.
3. Observe status/progress updates. Confirm a lost/reopened stream recovers the latest state from the conversion resource.
4. On completion, download and play the audio. Confirm the API did not expose a download before completion.
5. Confirm the input PDF and output audio are removed after the configured download window.

## Validate errors and boundaries

- Upload a non-PDF, empty/corrupt PDF, and a PDF above the configured size; each must fail with an actionable safe message and no queued conversion.
- Configure a nonexistent model or omit a required secret; readiness must fail and must not silently switch providers/models.
- Simulate a provider outage; the job must reach a clear retrying/failed state, never expose partial audio, and redact provider secrets from the response and logs.
- Submit above the per-deployment request/concurrency limit and confirm the API rejects excess work with a retryable response.

## Validate deployment isolation

1. Install a second release with a different hostname, model, credentials, and data scopes.
2. Submit one PDF to each release and verify that each worker uses only its own model/provider configuration and resources.
3. Confirm the two releases cannot read each other's database records, queue messages, source files, generated audio, or credentials.

## Test commands

The implementation must expose documented, reproducible commands from the repository root for:

- Python unit/integration/contract tests (`pytest`)
- Frontend component tests (`vitest`)
- Browser end-to-end tests (`playwright`)
- API contract and deployment-manifest validation
- Container build and local Kubernetes deployment/readiness check
