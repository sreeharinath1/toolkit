#!/usr/bin/env bash
set -Eeuo pipefail
for program in docker python3; do command -v "$program" >/dev/null || { echo "Missing $program"; exit 1; }; done
docker compose version
echo 'Disk free:'; df -h .
echo 'RAM available:'; free -h || true
ulimit -n
printf 'For SonarQube / Elasticsearch set host vm.max_map_count as required by their docs. Current: '
sysctl -n vm.max_map_count || true
