#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is required." >&2; exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Docker is not reachable. Check that Docker is running and your user can access it." >&2; exit 1
fi
echo "Opening the Toolkit dashboard on localhost:8765"
echo "Keep this process running. Use Ctrl+C to stop the dashboard."
exec python3 dashboard/app.py
