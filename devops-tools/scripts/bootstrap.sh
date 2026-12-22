#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
if [[ -e .env ]]; then echo '.env already exists; leaving unchanged'; exit 0; fi
cp .env.example .env
python3 - <<'PY2'
from pathlib import Path
from secrets import token_urlsafe
p=Path('.env')
s=p.read_text().replace('SONAR_DB_PASSWORD=CHANGE_ME','SONAR_DB_PASSWORD='+token_urlsafe(28)).replace('GRAFANA_ADMIN_PASSWORD=CHANGE_ME','GRAFANA_ADMIN_PASSWORD='+token_urlsafe(28)).replace('VAULT_DEV_ROOT_TOKEN=dev-only-change-me','VAULT_DEV_ROOT_TOKEN='+token_urlsafe(24))
p.write_text(s)
p.chmod(0o600)
PY2
echo 'Created devops-tools/.env (permissions 0600); never commit it.'
