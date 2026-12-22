#!/usr/bin/env python3
from pathlib import Path
import yaml
p=Path(__file__).resolve().parents[1]/'compose.yaml'
d=yaml.safe_load(p.read_text())
services=d.get('services',{})
assert len(services)==17, len(services)
assert 'loki-volume-init' in services
assert services['loki']['depends_on']['loki-volume-init']['condition']=='service_completed_successfully'
assert 'vault' in services and 'jenkins' in services and 'elasticsearch' in services
assert not any('/var/run/docker.sock' in str(x) for x in services['jenkins'].get('volumes',[]))
assert all(s.get('networks')==['tools'] for s in services.values())
print(f'Static PASS: {len(services)} services, {len(d["volumes"])} persistent volumes')
