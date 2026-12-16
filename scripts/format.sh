#!/usr/bin/env bash
# Apply standard formatting: Ruff format for both Python services, Prettier for the web app.
# CI runs the non-mutating equivalents (ruff format --check, npm run format:check).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

ruff_for() {
  local dir="$1"
  if [[ -x "$dir/.venv/bin/ruff" ]]; then echo "$dir/.venv/bin/ruff"; else echo ruff; fi
}

(cd "$ROOT_DIR/services/api" && "$(ruff_for "$PWD")" format app tests migrations)
(cd "$ROOT_DIR/services/worker" && "$(ruff_for "$PWD")" format app tests)
npm --prefix "$ROOT_DIR/apps/web" run --silent format
