# DevOps Toolkit — EC2 Learning Platform

Modular Docker Compose DevOps toolkit on **one AWS EC2 instance**, integrating with an **existing Kubernetes cluster**. Fresh learning environment: not a production migration.

## Architecture

GitHub push → Jenkins → Maven/test → SonarQube quality gate → Trivy → Maven repository / GHCR → Helm → existing Kubernetes cluster → Prometheus/Grafana, Loki and alerts.

**Status:** The Jenkinsfile is a starter template, not a completed end-to-end pipeline. Deployment is deliberately disabled until real application credentials, Helm chart, scans and gates are configured.

## Services (16 application containers + 1 one-shot initializer)

| Compose profile | Tools |
|---|---|
| ci | Jenkins |
| quality | SonarQube + PostgreSQL |
| artifacts | Nexus Repository |
| secrets | single-node Vault **dev** (not HA) |
| monitoring | Prometheus, Grafana, Alertmanager, node-exporter, cAdvisor, blackbox-exporter |
| logging | Loki, Alloy, and a one-shot Loki volume-permission initializer |
| elk | Elasticsearch + Kibana (optional, resource-heavy) |
| security | Trivy one-shot |

Old `devops-tools/docker-compose.yml` and its Fluentd, JFrog, AWS KMS/3-node Vault files remain available for reference. **Do not mix their volumes into this fresh lab.**

## Getting started

Linux EC2 with Docker Engine + Docker Compose v2, sufficient disk and memory (16 vCPU/64 GiB RAM recommended for heavy profiles). For Elasticsearch and SonarQube, check `vm.max_map_count`.

```bash
cd devops-tools
bash scripts/preflight.sh
bash scripts/bootstrap.sh
docker compose -f compose.yaml config --quiet
bash scripts/check.sh

docker compose -f compose.yaml --profile monitoring --profile logging up -d
docker compose -f compose.yaml --profile ci --profile quality --profile artifacts up -d
# Only for optional labs:
docker compose -f compose.yaml --profile secrets up -d
docker compose -f compose.yaml --profile elk up -d
```

Web UIs are bound to **127.0.0.1** on EC2. Access using SSH tunnels or an authenticated VPN, never Internet-exposed ingress.

| App | Local port |
|---|---|
| Jenkins | 8080 |
| SonarQube | 9000 |
| Nexus | 8081 |
| Grafana | 3000 |
| Prometheus | 9090 |
| Alertmanager | 9093 |
| Vault dev | 8200 |
| Kibana | 5601 |

SSH example: `ssh -L 3000:127.0.0.1:3000 -L 8080:127.0.0.1:8080 ubuntu@YOUR_EC2_HOST`

## Loki storage permissions

Loki runs with UID/GID `10001` and a newly-created Docker named volume may initially be root-owned. Compose now runs `loki-volume-init` (BusyBox, root, scoped only to the `loki_data` named volume) before Loki, creates its storage directories and assigns UID/GID `10001`. The initializer is a one-shot container; it is **expected** to exit successfully rather than remain running. Verify with `docker compose -f compose.yaml --profile logging ps --all` and check Loki readiness using `curl -fsS http://127.0.0.1:3100/ready`. If it still fails, inspect `docker compose -f compose.yaml logs loki loki-volume-init`. Never run `docker compose down -v` for this repair.

## Image management

Images are configured in `devops-tools/.env.example` and overridden by locally bootstrapped `devops-tools/.env`. Some image tags are deliberately floating for learning. After cloning, **verify image manifest availability** and run `docker compose -f compose.yaml config --images` before pulling. Pin image digests after verifying on your target EC2 architecture.

## Integration

- `devops-tools/docs/K8S-INTEGRATION.md`: connect Jenkins to the **existing** cluster using scoped service-account permissions.
- `devops-tools/examples/Jenkinsfile`: starter pipeline; application and Helm integration deliberately disabled.
- `devops-tools/docs/RELEASE-CHECKLIST.md`: validation and troubleshooting.
- `.github/workflows/validate-toolkit.yml`: static Compose/YAML validation, no live deploy.
- `devops-tools/scripts/reset-fresh-lab.sh`: destructive reset only after explicit confirmation.

## Security and limitations

- Local `.env` generated with random lab passwords, Git-ignored.
- Docker socket access in Alloy and privileged cAdvisor are host-trust risks. Run on an isolated learning host.
- Vault dev mode and Elasticsearch without security **must never be exposed** publicly.
- `docker compose down -v` deletes lab data. Do not use it against old Compose projects.
- No existing Kubernetes nodes/workloads, legacy EC2 volumes or databases are changed by this code.
- **Not verified:** live image pulls, running services, automated deployments, dashboards, GitHub→Kubernetes E2E.

See the companion docs for deployment verification and follow-up implementation work.
