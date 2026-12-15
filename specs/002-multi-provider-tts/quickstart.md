# Quickstart: Validate Deepgram Speech Synthesis

This guide validates provider configuration and the existing PDF-to-MP3 flow. It uses the current local Kubernetes workflow and requires a valid Deepgram API key for a live conversion.

## Prerequisites

- Docker, `kind`, `kubectl`, Helm 3, and Python 3.12+
- A Deepgram API key stored in the local Kubernetes Secret
- A selectable-text PDF for end-to-end validation

Keep the API key in `.env.local`; never put it in Helm values or commit it.

## Configure and Start

1. Follow [run_local.md](../../run_local.md) to create `.env.local`.
2. Set `SPEECH_PROVIDER_API_KEY` in `.env.local` to the Deepgram key.
3. In `deploy/local/values.yaml`, configure:
   - `speechProvider: deepgram`
   - `speechModel: aura-2-thalia-en` (or another currently supported Deepgram TTS model)
   - `speechEndpoint: https://api.deepgram.com/v1`
   - `providerDisplayName: Deepgram`
   - `textProvider: ""` and `textModel: ""`
4. Start or rebuild the local deployment:

   ```sh
   ./scripts/start-local.sh
   ```

## Verify the Flow

1. Confirm readiness and public provider disclosure:

   ```sh
   curl --fail http://localhost:8080/health/ready
   curl --fail http://localhost:8080/api/v1/config
   ```

   The config response must list `Deepgram` in `providers` and must not contain credentials.

2. Open `http://localhost:8080`, upload the selectable-text PDF, and confirm the page identifies Deepgram before upload.
3. Wait for conversion completion, download the result, and confirm it is playable MP3 audio.
4. Repeat with `speechProvider: openai-compatible` and the existing OpenAI settings. Confirm the same public conversion flow and existing OpenAI behavior.
5. To stop the local environment, run `./scripts/stop-local.sh`; this removes the local cluster data.

## Focused Automated Checks

Run from the repository root:

```sh
PYTHONPATH=services/worker pytest services/worker/tests
PYTHONPATH=services/api pytest services/api/tests
helm lint deploy/helm/podpost
npm --prefix apps/web test
```

Provider unit tests must mock HTTP responses and cover the request URL, authentication header, text payload, MP3 response, rejected credentials, provider outage, and timeout without requiring a live API key. Live conversion is an opt-in acceptance check and may incur provider usage.
