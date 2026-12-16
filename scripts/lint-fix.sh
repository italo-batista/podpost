#!/usr/bin/env bash
# Apply safe automatic lint fixes: Ruff (safe fixes only) and ESLint --fix.
# Remaining findings are printed and make the script exit non-zero. CI runs the
# non-mutating checks (ruff check, npm run lint).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

ruff_for() {
  local dir="$1"
  if [[ -x "$dir/.venv/bin/ruff" ]]; then echo "$dir/.venv/bin/ruff"; else echo ruff; fi
}

status=0
(cd "$ROOT_DIR/services/api" && "$(ruff_for "$PWD")" check --fix app tests migrations) || status=1
(cd "$ROOT_DIR/services/worker" && "$(ruff_for "$PWD")" check --fix app tests) || status=1
npm --prefix "$ROOT_DIR/apps/web" run --silent lint:fix || status=1
exit "$status"
