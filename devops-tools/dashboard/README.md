# DevOps Toolkit Control Center

Authenticated web control plane for the DevOps learning stack. Manage Docker Compose services, network settings, host ports, credentials and image tags.

## Features

- Responsive overview with running/stopped counts and group controls.
- Individual Start/Stop controls for supported tools.
- Central settings for bind addresses, dashboard port, service ports, passwords and image tags.
- Live port updates: when a port or tool bind address changes, only affected running containers are recreated. Compose named volumes are retained.
- Dashboard listener bind and port changes trigger an automatic listener restart.
- Strong generated credentials; .env is written with mode 0600.
- Fixed service allowlist; no arbitrary shell commands.

## Install or update on EC2

Run from your EC2 instance:

    cd /home/ec2-user/toolkit
    git pull --ff-only origin main
    cd devops-tools
    chmod +x dashboard/start.sh
    ./dashboard/start.sh

Requires Python 3. Docker and Docker Compose are needed for service controls, but the dashboard process can start while Docker is unavailable.

On first run, the terminal prints the generated dashboard login once. Username: admin. Password: the generated value printed in the terminal. Save it in a password manager. Never commit or share it.

## Open the dashboard

Default address: http://YOUR_EC2_PUBLIC_IP:8765 (bind 0.0.0.0, port 8765). Tool UI ports also default to 0.0.0.0 so they can be opened directly through the EC2 public IP when their service profile is running.

In the EC2 Security Group, allow TCP 8765 only from your current public IP as a /32 source. Never expose this administration panel to 0.0.0.0/0. Basic Authentication protects the dashboard, but plain HTTP does not encrypt credentials. Use an SSH tunnel, VPN or HTTPS reverse proxy over untrusted networks.

## Configuration

Open Configuration in the left navigation. Settings are grouped into Network, Service ports, Credentials and Images. Press Save & apply changes.

### Network

- Dashboard bind: 0.0.0.0 listens on all EC2 interfaces; 127.0.0.1 is local-only.
- Dashboard port: listener port for the control panel.
- Tool UI bind: defaults to 0.0.0.0 so published service ports listen on all EC2 interfaces; 127.0.0.1 switches them back to EC2-local only. This setting affects every published UI/exporter port.

Changing dashboard bind or port restarts the dashboard listener automatically. Reopen the browser at the new address/port. If the selected port is occupied or blocked by the Security Group, recover over SSH by editing TOOLKIT_DASHBOARD_BIND and TOOLKIT_DASHBOARD_PORT in devops-tools/.env, then start the dashboard again.

### Service ports and live apply

| Setting | Service | Default |
|---|---|---:|
| JENKINS_HTTP_PORT | Jenkins | 8080 |
| SONAR_PORT | SonarQube | 9000 |
| NEXUS_PORT | Nexus | 8081 |
| GRAFANA_PORT | Grafana | 3000 |
| PROMETHEUS_PORT | Prometheus | 9090 |
| ALERTMANAGER_PORT | Alertmanager | 9093 |
| VAULT_PORT | Vault | 8200 |
| KIBANA_PORT | Kibana | 5601 |
| ELASTIC_PORT | Elasticsearch | 9200 |
| LOKI_PORT | Loki | 3100 |
| NODE_EXPORTER_PORT | Node Exporter | 9100 |
| CADVISOR_PORT | cAdvisor | 8082 (container 8080) |
| BLACKBOX_PORT | Blackbox Exporter | 9115 |
| ALLOY_PORT | Alloy UI | 12345 |

When a changed service is running, Save & apply executes Docker Compose with --force-recreate for that service. The old container is replaced and the new host port is applied; named volumes are retained. Stopped services use the new port on their next start. Defaults: Jenkins 8080, SonarQube 9000, Nexus 8081, Grafana 3000, Prometheus 9090, Alertmanager 9093, Vault 8200, Kibana 5601, Elasticsearch 9200, Loki 3100, Node Exporter 9100, cAdvisor 8082, Blackbox Exporter 9115, Alloy UI 12345.

If Docker cannot bind the new port because another process is using it, the dashboard reports the service and Compose error. A Docker/Compose runtime failure after the `.env` write is reported separately: the UI confirms that settings were persisted and verified even if a running container could not be updated. Choose a free port and save again. Port changes do not automatically modify AWS Security Group rules.

Changing BIND_IP recreates all currently running services that publish ports, including Node Exporter, cAdvisor, Blackbox Exporter and Alloy. Existing `.env` files keep their previous value: after updating an older checkout, select `0.0.0.0` in Network and press Save & apply changes once to migrate running containers.

### Credentials

- Dashboard admin: username admin; a changed password takes effect immediately and the browser may ask you to authenticate again.
- Grafana: username admin. If running, the dashboard attempts live password rotation. If stopped, the value is saved for initialization; an existing Grafana volume may require starting Grafana and saving again.
- SonarDB: if running, the dashboard alters the PostgreSQL sonar user's password and recreates SonarQube to reconnect. If stopped, an existing DB volume may require starting Code Quality and applying the password again.
- Vault dev token: changing it recreates the Vault development container. Its in-memory development state resets.

### Container images

Image tags are saved to .env and used when a service is next created. Changing an image tag does not pull the image automatically. To fetch a new image over SSH, run docker compose pull SERVICE, then recreate/start the service.

## Troubleshooting

### Dashboard page does not open

    cd /home/ec2-user/toolkit/devops-tools
    grep -E '^(TOOLKIT_DASHBOARD_BIND|TOOLKIT_DASHBOARD_PORT)=' .env
    sudo ss -lntp

Confirm the listener address/port, Security Group rule and dashboard process. If the saved listener port is wrong, edit those two values in .env over SSH and rerun ./dashboard/start.sh.

### Docker status unavailable

    sudo systemctl status docker
    docker compose version
    docker compose -f compose.yaml ps -a

Ensure the EC2 user can access Docker. On Amazon Linux, if appropriate, add the user to the docker group and log out/in with sudo usermod -aG docker ec2-user.

### Port change did not apply

- Confirm the service was Running when you saved.
- Read the dashboard result for any Compose error.
- Check whether the new port is occupied with sudo ss -lntp.
- Inspect service logs with docker compose -f compose.yaml logs --tail=100 SERVICE.
- Confirm the EC2 Security Group allows the port from your IP if connecting externally.

## Security and learning-lab limitations

- Restrict dashboard TCP 8765 to your own IP, or use SSH/VPN/HTTPS.
- Keep tool UI bind at 127.0.0.1 unless direct access is required. If enabling 0.0.0.0, allow only the required ports from your IP.
- .env contains secrets, is permissioned 0600, and must never be committed.
- Vault runs in development mode only; it is not production-ready.
- Elasticsearch security is disabled in this learning Compose stack; keep it private.
- Jenkins and Nexus may generate their own first-login credentials in persistent volumes.
- ELK is memory intensive; avoid starting every stack on a small EC2 instance.
- Stopping containers preserves named volumes. The dashboard does not remove volumes.
