# DevOps Toolkit Control Center

A small Python-standard-library dashboard for the existing `compose.yaml` profile-based lab.

## Start

From `/root/toolkit/devops-tools`:

```bash
chmod +x dashboard/start.sh
./dashboard/start.sh
```

Open locally on the EC2 host at `http://127.0.0.1:8765`.

From your Windows laptop, create an SSH tunnel (keep it open):

```powershell
ssh -i "C:\\path\\to\\key.pem" -N -L 8765:127.0.0.1:8765 ec2-user@YOUR_EC2_PUBLIC_IP
```

Then open `http://localhost:8765` in your laptop browser.

## What it controls

Individual services and groups: CI/CD, Code Quality (SonarQube and its PostgreSQL database), Monitoring, Logging, Artifacts, Secrets Lab and optional ELK. Starting a service enables its Compose profile and lets Compose start declared dependencies. Group stop includes the SonarQube database. Stopping containers preserves named volumes. Status checks explicitly enable all Compose profiles so inactive-profile containers are still detected.

The panel uses only a fixed service/group allowlist; it does not accept arbitrary shell commands. It binds to `127.0.0.1` only. **Do not change the bind address or expose port 8765 in the EC2 security group.** Access it through SSH tunnelling.

## Notes

- Uses the existing `compose.yaml`; it does not start the historical `docker-compose.yml`.
- Dashboard requires Python 3 and Docker Compose (plugin or standalone).
- Optional ELK is memory-intensive. Avoid running it alongside every other stack on a small instance.
- Vault is configured in development mode and is not suitable for real secrets or production.
- The dashboard is a local learning-lab control panel, not a production management API.
