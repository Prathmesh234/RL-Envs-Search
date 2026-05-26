#!/usr/bin/env bash
# Build and start the RL Environment Search stack (app + prometheus) via
# Docker Compose. Reads .env from project root; docker compose will fail fast
# if required keys are missing.
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f .env ]; then
  echo "ERROR: .env not found in $(pwd)." >&2
  echo "       Run: cp .env.example .env  and fill in the required keys." >&2
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: docker is not installed or not on PATH." >&2
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "ERROR: docker daemon is not running. Start Docker Desktop and retry." >&2
  exit 1
fi

echo "Building and starting rl-env-search stack..."
echo "  app:        http://localhost:8000"
echo "  prometheus: http://localhost:9090"
echo ""
exec docker compose up --build "$@"

