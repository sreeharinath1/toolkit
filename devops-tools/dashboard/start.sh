#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is required." >&2
  exit 1
fi
# Start the control panel even when Docker is stopped or not yet configured.
# The dashboard creates a protected .env with generated secrets on first launch.
exec python3 dashboard/app.py
