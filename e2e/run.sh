#!/usr/bin/env bash
# Run the browser E2E tests in the official Playwright image (no local browser
# or system libraries needed). The app must already be running (docker compose).
#   BASE_URL=http://192.168.1.33:3000 ./e2e/run.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${E2E_OUT:-$HERE/.out}"
mkdir -p "$OUT/shots"
# Docker Desktop's Windows CLI (used from WSL) needs Windows paths for volumes.
host_path() {
  if command -v wslpath >/dev/null && [[ "$(command -v docker)" == /mnt/* ]]; then wslpath -w "$1"; else echo "$1"; fi
}
docker run --rm --ipc=host \
  -e BASE_URL="${BASE_URL:-http://192.168.1.33:3000}" \
  -e STUDENT_EMAIL="${STUDENT_EMAIL:-student@example.com}" \
  -v "$(host_path "$HERE"):/src:ro" -v "$(host_path "$OUT"):/out" \
  mcr.microsoft.com/playwright:v1.49.1-noble \
  bash -c 'cp -r /src /work && cd /work && npm install --no-audit --no-fund --silent && npx playwright test "$@"' -- "$@"
