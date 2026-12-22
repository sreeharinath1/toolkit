#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
echo 'DANGER: deletes ALL named volumes for the NEW devops-learning project!'
read -r -p 'Type DELETE-LEARNING-DATA to continue: ' confirm
[[ "$confirm" == DELETE-LEARNING-DATA ]] || { echo 'Cancelled'; exit 1; }
docker compose -f compose.yaml --profile ci --profile quality --profile artifacts --profile secrets --profile monitoring --profile logging --profile elk down --volumes
