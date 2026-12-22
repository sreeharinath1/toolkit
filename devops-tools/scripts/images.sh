#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
[[ -f .env ]] || { echo 'Run bash scripts/bootstrap.sh'; exit 1; }
echo 'Configured images (no updates made):'
docker compose -f compose.yaml config --images
if [[ "${1:-}" == '--pull' ]]; then
  echo "Pulling requested profile: ${COMPOSE_PROFILES:-monitoring}"
  docker compose -f compose.yaml --profile "${COMPOSE_PROFILES:-monitoring}" pull
fi
