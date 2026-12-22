#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
[[ -f .env ]] || { echo 'Run bash scripts/bootstrap.sh'; exit 1; }
docker compose -f compose.yaml config --quiet
printf '\nImages:\n'
docker compose -f compose.yaml config --images
printf '\nRunning services:\n'
docker compose -f compose.yaml ps
