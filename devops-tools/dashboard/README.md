# DevOps Toolkit Control Center

The Python-standard-library dashboard controls the services in `compose.yaml`, initializes missing environment settings, and provides a protected settings page.

## Start the dashboard

From the `devops-tools` directory:

```bash
chmod +x dashboard/start.sh
./dashboard/start.sh
```

On first launch, the dashboard creates `.env` from `.env.example`, generates strong unique passwords and writes the file with permissions `0600`. The terminal prints the initial dashboard password **once**. Sign in with username `admin` and that generated password. Save it in a password manager; change it later in **Toolkit configuration**.

The dashboard starts even if Docker is stopped. If Docker Compose is unavailable, the dashboard still opens and shows the actual status/action error rather than failing to launch.

## Open from your laptop

The default dashboard listener is `0.0.0.0:8765`, protected by HTTP Basic Authentication. Open:

```text
http://YOUR_EC2_PUBLIC_IP:8765
```

In the EC2 Security Group, allow TCP 8765 **only from your own public IP/32**. Do not expose this control panel to `0.0.0.0/0`. Use HTTPS through a reverse proxy/VPN for access over untrusted networks.

To use localhost-only mode, open **Toolkit configuration**, set Dashboard bind address to `127.0.0.1`, save, then restart the dashboard. Use an SSH tunnel to access it remotely.

## Configure from the dashboard

Open **Toolkit configuration** to view or change:

- Dashboard bind address and port.
- Tool web UI bind address and each published service port.
- Dashboard login password.
- Grafana admin password (username: `admin`).
- SonarQube PostgreSQL password.
- Vault development root token.

Image names and other Compose defaults are prefilled from `.env.example`. The dashboard never overwrites existing non-empty passwords. Changes are written atomically to `.env`. If Grafana or SonarDB is running, changing its password also rotates the live account; if stopped, the new value is used on first initialization, while an existing persistent volume may need the service started before you save the new password again. Changing the Vault dev token recreates Vault and resets its development state. Dashboard bind, port and login changes require restarting `./dashboard/start.sh`. If you change the dashboard password, use the new password after restart.

The tool web UI bind address defaults to `127.0.0.1` so individual tools are not published on every network interface by default. Change it to `0.0.0.0` only when needed, and restrict each corresponding EC2 Security Group port to your own IP.

## Services

The dashboard has individual and group start/stop controls for CI/CD, Code Quality, Monitoring, Logging, Artifacts, Secrets Lab and optional ELK. It uses a fixed service/group allowlist and never accepts arbitrary shell commands. Compose named volumes are retained when containers are stopped.

## Important security notes

- The dashboard is protected with HTTP Basic Authentication. Use a strong unique dashboard password and restrict inbound access to your own IP.
- Basic Authentication is not encrypted by plain HTTP. Use a VPN/SSH tunnel or HTTPS reverse proxy when accessing it over an untrusted network.
- `.env` contains secrets and is excluded from Git; never commit it or paste its contents into chat.
- Vault runs in development mode and is for learning only, not production secrets.
- Jenkins and Nexus may generate their own first-login credentials inside their persistent volumes; those are not controlled by the Compose environment settings.
- Optional ELK is resource-heavy. Avoid running it alongside every other stack on a small EC2 instance.
