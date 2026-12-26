#!/usr/bin/env python3
"""Static validation for the DevOps Toolkit Compose stack and public port map."""
from pathlib import Path
import re
import yaml

ROOT = Path(__file__).resolve().parents[1]
compose = yaml.safe_load((ROOT / "compose.yaml").read_text())
services = compose.get("services", {})
env = {}
for line in (ROOT / ".env.example").read_text().splitlines():
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        key, value = line.split("=", 1)
        env[key] = value

assert len(services) == 16, len(services)
assert {"vault", "jenkins", "elasticsearch", "alloy", "node-exporter", "cadvisor", "blackbox-exporter"} <= set(services)
assert all(s.get("networks") == ["tools"] for s in services.values())
assert not any("/var/run/docker.sock" in str(x) for x in services["jenkins"].get("volumes", []))
assert env.get("BIND_IP") == "0.0.0.0", "Fresh installs must bind published tool ports to all interfaces"

published = {}
for name, service in services.items():
    for mapping in service.get("ports", []):
        spec = mapping if isinstance(mapping, str) else str(mapping.get("published", ""))
        assert "${BIND_IP:-0.0.0.0}" in spec, f"{name} must use configurable BIND_IP: {spec}"
        matches = re.findall(r"\$\{([A-Z_]+)(?::-([^}]+))?\}", spec)
        port_keys = [key for key, _default in matches if key in env]
        assert port_keys, f"Port mapping must use an environment variable: {name} {spec}"
        port_key = port_keys[-1]
        assert port_key in env, f"Missing {port_key} in .env.example"
        host_port = env[port_key]
        assert host_port not in published, f"Host port collision: {host_port} used by {published.get(host_port)} and {name}"
        published[host_port] = name

required_ports = {
    "JENKINS_HTTP_PORT", "SONAR_PORT", "NEXUS_PORT", "GRAFANA_PORT",
    "PROMETHEUS_PORT", "ALERTMANAGER_PORT", "VAULT_PORT", "KIBANA_PORT",
    "ELASTIC_PORT", "LOKI_PORT", "NODE_EXPORTER_PORT", "CADVISOR_PORT",
    "BLACKBOX_PORT", "ALLOY_PORT",
}
assert required_ports <= set(env), f"Missing port defaults: {required_ports - set(env)}"
assert len(published) >= 14, f"Expected 14 published endpoints, found {len(published)}"
print(f"Static PASS: {len(services)} services, {len(published)} configurable published endpoints, {len(compose['volumes'])} persistent volumes")
