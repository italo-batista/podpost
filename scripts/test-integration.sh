#!/usr/bin/env bash
# Run the offline API and worker integration suites (pytest marker "integration").
#
# Provider credentials are removed from the environment and HTTP(S) proxies point to a
# closed local port, so any request that escapes the HTTPX test transports fails instead
# of reaching a paid provider. The worker suite also refuses un-intercepted HTTPX requests.
#
# Python: uses services/<name>/.venv when present, else $PYTHON (default "python").
# Install dependencies first:  python -m pip install -e 'services/api[dev]' -e 'services/worker[dev]'
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

unset SPEECH_PROVIDER_API_KEY OPENAI_API_KEY DEEPGRAM_API_KEY PROVIDER_API_KEY || true
export HTTP_PROXY="http://127.0.0.1:9" HTTPS_PROXY="http://127.0.0.1:9"
export http_proxy="$HTTP_PROXY" https_proxy="$HTTPS_PROXY"
export NO_PROXY="127.0.0.1,localhost,testserver" no_proxy="127.0.0.1,localhost,testserver"

status=0
for service in api worker; do
  dir="$ROOT_DIR/services/$service"
  python="${PYTHON:-python}"
  [[ -x "$dir/.venv/bin/python" ]] && python="$dir/.venv/bin/python"
  printf '\n== %s integration tests ==\n' "$service"
  (cd "$dir" && PYTHONPATH=. "$python" -m pytest -m integration tests "$@") || status=1
done
exit "$status"
