# DevOps Toolkit — AWS EC2 Learning Lab

> **A practical, self-hosted DevOps training workspace.** Run popular DevOps tools with Docker Compose on **one Amazon Linux 2023 EC2 instance**, then connect Jenkins to an **existing Kubernetes cluster**. This repository is a **learning lab**, not a production-ready CI/CD platform.

**Repository:** https://github.com/sreeharinath1/toolkit  
**Working directory:** `/root/toolkit/devops-tools` (example EC2 checkout)  
**Current Compose file:** `devops-tools/compose.yaml`  
**Status:** Core monitoring, logging and CI tool containers were started and key endpoints verified on the owner's EC2 host on **22 December 2026**; full Jenkins-to-Kubernetes delivery is **not yet implemented or tested**.

## Table of contents

1. [What this project does](#1-what-this-project-does)
2. [Architecture and tool responsibilities](#2-architecture-and-tool-responsibilities)
3. [Exactly what has been completed](#3-exactly-what-has-been-completed)
4. [Prerequisites and EC2 sizing](#4-prerequisites-and-ec2-sizing)
5. [Fresh installation — start to finish](#5-fresh-installation--start-to-finish)
6. [Start, stop, update and inspect services](#6-start-stop-update-and-inspect-services)
7. [Open each web UI securely](#7-open-each-web-ui-securely)
8. [First login and setup](#8-first-login-and-setup)
9. [Health and readiness tests](#9-health-and-readiness-tests)
10. [Troubleshooting common real EC2 errors](#10-troubleshooting-common-real-ec2-errors)
11. [Project files and folder map](#11-project-files-and-folder-map)
12. [CI/CD and Kubernetes integration roadmap](#12-cicd-and-kubernetes-integration-roadmap)
13. [Security, data and cost precautions](#13-security-data-and-cost-precautions)
14. [Current limitations and next milestones](#14-current-limitations-and-next-milestones)

## 1. What this project does

This toolkit hosts **16 defined application/tool services** in one Docker Compose project named `devops-learning`. You can bring up services **group by group** using Compose profiles, practice installing and troubleshooting tools, and later build an end-to-end deployment pipeline to your **already-running** Kubernetes cluster.

- **EC2 Docker Compose host:** Jenkins, SonarQube, Nexus, Vault dev, observability and security-learning tools.
- **Existing Kubernetes cluster:** stays separate. No new cluster is created by this toolkit.
- **GitHub:** stores versioned configuration and runs a **static validation** workflow. GitHub Actions does **not** deploy to Kubernetes.
- **Application pipeline:** planned / starter only. Current Jenkinsfile tests a Maven application when such an app and build agent exist, but security gates and Helm deployment are not functional yet.

The existing historical `devops-tools/docker-compose.yml` with older JFrog, Fluentd and Vault HA configuration has **not** been deleted. Use only `compose.yaml` for the new setup; do not run both Compose stacks against the same lab.

## 2. Architecture and tool responsibilities

### Target workflow (not yet fully connected)

```text
Developer pushes application source to GitHub
                    |
                    v
        Jenkins pipeline + build agent
                    |
          Maven build + unit tests
                    |
             SonarQube analysis
                    |
            Quality Gate decision
                    |
       Trivy filesystem/image scanning
                    |
       Publish package to Nexus and/or
       container image to a registry
                    |
           Helm upgrade / rollback
                    |
          EXISTING Kubernetes cluster
                    |
      Prometheus + Grafana + Loki + alerts
```

**Important:** This diagram is the **goal**, not a claim that a working end-to-end application pipeline has already been delivered.

### Services and what you learn

| Profile | Service | Purpose | Browser port on EC2 loopback |
|---|---|---|---|
| `ci` | Jenkins | Pipelines, jobs, agents, CI/CD orchestration | `8080` |
| `quality` | SonarQube | Code quality, maintainability, security analysis | `9000` |
| `quality` | PostgreSQL 17 | SonarQube database; **not** a general app database | Internal `5432` |
| `artifacts` | Nexus Repository | Maven packages and other artifacts | `8081` |
| `monitoring` | Prometheus | Collect and query metrics | `9090` |
| `monitoring` | Grafana | Dashboards and data-source queries | `3000` |
| `monitoring` | Alertmanager | Route Prometheus alerts; receiver must be configured | `9093` |
| `monitoring` | Node Exporter | EC2 host metrics | `9100` |
| `monitoring` | cAdvisor | Container usage metrics | `8082` (container `8080`) |
| `monitoring` | Blackbox Exporter | HTTP probe checks | `9115` |
| `logging` | Loki | Log storage and querying | `3100` |
| `logging` | Grafana Alloy | Collect Docker container logs and send to Loki | UI `12345` |
| `secrets` | Vault **dev** | Practice secrets APIs; **not secure/HA** | `8200` |
| `elk` | Elasticsearch | Optional heavy log-search learning lab | `9200` |
| `elk` | Kibana | Optional Elasticsearch search UI | `5601` |
| `security` | Trivy | One-shot vulnerability scanning tool | No UI |

**Profiles are optional bundles**, not separate Kubernetes namespaces. `monitoring` and `logging` are the easiest place to start; `elk` can demand additional CPU, RAM and disk.

## 3. Exactly what has been completed

### Repository work

- Added the new `devops-tools/compose.yaml`, with isolated `devops-learning` project/network and dedicated named volumes.
- Added `.env.example` and `scripts/bootstrap.sh` for locally generated lab credentials; local `.env` must **not** be committed.
- Added Prometheus scrape rules, sample alerts, Grafana provisioning, Loki/Alloy logging and Blackbox checks.
- Added preflight/check/image/reset scripts and the example Jenkins pipeline.
- Added GitHub Actions config validation and installation/integration guides.
- Preserved old Compose, JFrog and older Vault/Fluentd material for reference.

### EC2 evidence from 22 Dec 2026

The following was **reported directly from the running EC2 terminal**, not remotely independently tested by this README:

| Item | Reported evidence |
|---|---|
| Docker/Compose | Docker images pulled; Compose containers launched |
| Jenkins | Container healthy; `GET /login` returned HTTP `200` |
| SonarQube | Version `26.12.0.136340`, `GET /api/system/status` returned `{"status":"UP"}`; restarts `0` at last check |
| SonarQube PostgreSQL | Docker health status `healthy` |
| Nexus | Status API returned HTTP `200` |
| Grafana | `/api/health` returned database `ok`; version `13.4.0` |
| Prometheus | `/-/ready` returned “Prometheus Server is Ready.” |
| Loki | `/ready` returned HTTP `200` and `ready` after volume permission repair |
| Node Exporter, Alertmanager, Alloy, Blackbox | Containers running; no complete exporter/ingestion/notification E2E claim |
| cAdvisor | Container Docker health status `healthy` |

**Still pending:** browser configuration, full observability checks, pipeline credentials, actual Maven project build, scanning/quality-gate enforcement, registry publishing, and existing Kubernetes deployment.

## 4. Prerequisites and EC2 sizing

- Amazon Linux 2023 / another supported Linux host with SSH access.
- Docker Engine, Docker Compose (plugin **or** standalone `docker-compose` binary), Git, Python 3 and curl.
- Enough CPU, memory and disk for Java services. The test host reported **~15 GiB RAM** and a **30 GB root disk** with only **~22 GB free** at one point; monitor capacity, especially Nexus artifacts and container images.
- Correct kernel setting for SonarQube/Elasticsearch: `vm.max_map_count=524288`.
- EC2 security group: SSH (`22`) only from trusted IPs. **Do not open** Jenkins/SonarQube/Nexus/Grafana/etc. ports publicly.

Check host prerequisites:

```bash
cat /etc/os-release
uname -m
free -h
df -h /
docker --version
docker-compose version         # works on the tested EC2 instance
# If you installed the Compose CLI plugin, use:
# docker compose version
```

### Docker installation (Amazon Linux 2023, fresh EC2 only)

If Docker is **not already installed**:

```bash
sudo dnf install -y docker git curl python3
sudo systemctl enable --now docker
sudo docker info
```

To use the **same standalone Compose style as the tested EC2**, install a release version of the Docker Compose standalone binary from the [official GitHub releases](https://github.com/docker/compose/releases). Example used in this lab:

```bash
sudo curl -fSL \
  https://github.com/docker/compose/releases/download/v5.6.0/docker-compose-linux-x86_64 \
  -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
docker-compose version
```

Above example is for `x86_64`; for ARM64 choose the matching release asset. Prefer the Compose CLI plugin when it is available through a trusted package source. You only need **one** working Compose command.

**Important difference:** The helper scripts `preflight.sh`, `check.sh` and `images.sh` in the original repo invoke **`docker compose` (plugin syntax)**. When only the standalone **`docker-compose`** binary is installed, use the explicit `docker-compose -f compose.yaml ...` commands below instead. A missing plugin does *not* mean standalone Compose is broken.

## 5. Fresh installation — start to finish

### Step 1: Clone repository

```bash
cd /root
git clone https://github.com/sreeharinath1/toolkit.git
cd /root/toolkit/devops-tools
pwd
ls -la compose.yaml .env.example
```

If the repo is already cloned:

```bash
cd /root/toolkit
git status --short
git pull --ff-only origin main
cd devops-tools
```

If `git status --short` shows local edits, **review or commit/back up** those changes before pulling. Do not blindly use `git reset --hard`.

### Step 2: Check host kernel setting

```bash
sudo sysctl -w vm.max_map_count=524288
echo 'vm.max_map_count=524288' | sudo tee /etc/sysctl.d/99-sonarqube.conf
sudo sysctl --system
sysctl vm.max_map_count
```

Expected final setting: `vm.max_map_count = 524288`. On Amazon Linux, `sysctl --system` may print unrelated network-key “Invalid argument” warnings; verify **this exact setting** and the application logs, rather than assuming all sysctl keys failed.

### Step 3: Create local configuration

```bash
cd /root/toolkit/devops-tools
bash scripts/bootstrap.sh
test -f .env && echo 'Local .env exists'
stat -c '%a %n' .env    # expect 600 on Linux
```

- If `.env` already exists, `bootstrap.sh` **leaves it unchanged**.
- It generates private values for SonarQube's PostgreSQL user, Grafana admin and Vault's dev token.
- It does **not** rotate Jenkins or Nexus setup passwords.
- **Never copy `.env`, tokens, SSH keys or passwords into a GitHub commit, issue, logs or public chat.**

### Step 4: Validate before starting

```bash
docker-compose -f compose.yaml config --quiet
docker-compose -f compose.yaml config --images
```

**Why `-f compose.yaml`?** This folder contains **two** recognized names: `compose.yaml` (new) and `docker-compose.yml` (legacy). Running `docker-compose ps` without `-f` can show a “multiple config files” warning; use the **new file explicitly**.

### Step 5: Pull and run monitoring + logging first

```bash
docker-compose -f compose.yaml \
  --profile monitoring \
  --profile logging pull

docker-compose -f compose.yaml \
  --profile monitoring \
  --profile logging up -d

docker-compose -f compose.yaml ps -a
```

This starts Prometheus, Grafana, Alertmanager, Node Exporter, cAdvisor, Blackbox, Loki and Alloy.

### Step 6: Pull and run Jenkins + SonarQube + Nexus

```bash
docker-compose -f compose.yaml \
  --profile ci \
  --profile quality \
  --profile artifacts pull

docker-compose -f compose.yaml \
  --profile ci \
  --profile quality \
  --profile artifacts up -d

docker-compose -f compose.yaml ps -a
```

SonarQube starts **after** PostgreSQL passes its health check. SonarQube and Nexus may take additional startup time even after Docker says `Started`; use their HTTP readiness checks.

### Step 7: Optional tools — only when needed

```bash
# Development-only Vault; in-memory dev mode (not HA)
docker-compose -f compose.yaml --profile secrets up -d

# Resource-heavy; security disabled in sample ELK stack
docker-compose -f compose.yaml --profile elk up -d

# Trivy entrypoint currently prints its help; scanning integration pending
docker-compose -f compose.yaml --profile security run --rm trivy
```

Do **not** run optional ELK just to prove the main learning lab works. Vault dev mode and sample ELK settings are **not suitable for Internet exposure or production secrets**.

## 6. Start, stop, update and inspect services

Run from `/root/toolkit/devops-tools`. All examples use the verified standalone Compose syntax.

| Task | Command |
|---|---|
| Show running and stopped | `docker-compose -f compose.yaml ps -a` |
| Tail one service | `docker-compose -f compose.yaml logs --tail=80 sonarqube` |
| Follow Loki logs | `docker-compose -f compose.yaml logs -f loki` |
| Restart one service | `docker-compose -f compose.yaml restart sonarqube` |
| Stop Jenkins | `docker-compose -f compose.yaml stop jenkins` |
| Start Jenkins again | `docker-compose -f compose.yaml --profile ci up -d jenkins` |
| Show named volumes | `docker volume ls --filter name=devops-learning` |
| Usage snapshot | `docker stats --no-stream` |
| Show images in config | `docker-compose -f compose.yaml config --images` |

### Restart the whole installed lab

```bash
docker-compose -f compose.yaml \
  --profile monitoring --profile logging \
  --profile ci --profile quality --profile artifacts up -d
```

### Stop all these services **without deleting data**

```bash
docker-compose -f compose.yaml \
  --profile monitoring --profile logging \
  --profile ci --profile quality --profile artifacts stop
```

For a controlled Compose project teardown, use `down` **without `-v`**. Docker named volumes remain; they are **not** a backup. Avoid reusing or deleting the legacy stack's data.

### Pulling new images / updating Git

```bash
cd /root/toolkit
git status --short
git pull --ff-only origin main
cd devops-tools
docker-compose -f compose.yaml config --quiet

# Explicitly pull/update only the profiles you intend to maintain:
docker-compose -f compose.yaml \
  --profile monitoring --profile logging \
  --profile ci --profile quality --profile artifacts pull

docker-compose -f compose.yaml \
  --profile monitoring --profile logging \
  --profile ci --profile quality --profile artifacts up -d
```

**Before upgrades:** back up data, review the exact tags and release notes; `latest` and `community` floating tags may change application versions and cause irreversible schema upgrades. Never blindly deploy all updates on a valuable lab.

## 7. Open each web UI securely

Fresh installs default the dashboard and all published tool endpoints to **all EC2 interfaces** (`0.0.0.0`) for direct public-IP access. Existing `.env` files preserve their previous setting; after updating, open Dashboard → Configuration → Network, select `0.0.0.0` for Tool UI bind and Save & apply once to recreate running services. This does not open AWS networking by itself: add Security Group ingress only from your current public IP (/32), never `0.0.0.0/0`. Use SSH/VPN/HTTPS on untrusted networks.

For direct access, use `http://YOUR_EC2_PUBLIC_IP:PORT` after adding a narrowly scoped Security Group rule. Alternatively, from **Windows PowerShell**, use this SSH tunnel:

```powershell
ssh -i "C:\path\to\your-key.pem" -N -L 8080:127.0.0.1:8080 -L 9000:127.0.0.1:9000 -L 8081:127.0.0.1:8081 -L 3000:127.0.0.1:3000 -L 9090:127.0.0.1:9090 -L 9093:127.0.0.1:9093 ec2-user@YOUR_EC2_PUBLIC_IP
```

Use the actual SSH user/key/hostname; Amazon Linux 2023 commonly uses `ec2-user` even if you later switch to `root` on the EC2 terminal. If a local port is already occupied, change the **left-hand** forwarding port. The tunnel method needs only SSH (`22`) in the Security Group. For direct access, add TCP ingress only from your current public IP (/32) for the dashboard `8765` and the service ports you actually run: `8080, 9000, 8081, 3000, 9090, 9093, 8200, 5601, 9200, 3100, 9100, 8082, 9115, 12345`. Never use `0.0.0.0/0`.

| UI | URL **on your laptop** with tunnel running |
|---|---|
| Jenkins | http://localhost:8080 |
| SonarQube | http://localhost:9000 |
| Nexus | http://localhost:8081 |
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |
| Alertmanager | http://localhost:9093 |
| Node Exporter | http://localhost:9100 |
| cAdvisor | http://localhost:8082 |
| Blackbox Exporter | http://localhost:9115 |
| Loki | http://localhost:3100 |
| Alloy UI | http://localhost:12345 |

The URLs above are local tunnel endpoints. For direct EC2 access, use `http://YOUR_EC2_PUBLIC_IP:PORT` with the matching Security Group rule. Only services whose Compose profile is running will respond. PostgreSQL stays internal and Trivy has no web port.

## 8. First login and setup

### Jenkins

1. Visit http://localhost:8080 through the SSH tunnel.
2. Read the initial unlock code **locally** on EC2:

   ```bash
   docker exec devops-learning-jenkins-1 \
     cat /var/jenkins_home/secrets/initialAdminPassword
   ```

3. Unlock Jenkins, install the suggested plugins, create a **new** administrator account and password.
4. Configure Jenkins URL and appropriate user/agent credentials.
5. Check Git and Pipeline plugins. The repository's `jenkins/plugins.txt` is a **recommended plugin list**, not proof those plugins are installed.
6. Jenkins base image/container does **not** automatically provide a working Maven+Docker+kubectl+Helm build agent. Provision a suitable agent before using the example pipeline.

### SonarQube

1. Open http://localhost:9000.
2. Finish the first-login flow and rotate the default admin password if active.
3. After you have a real Java/Maven project, create its SonarQube project and a minimal-scoped analysis token.
4. Add the token as **Jenkins credentials**, not in Git or printed in a shell script. Use Jenkins-internal service URL `http://sonarqube:9000`.
5. Configure an appropriate Quality Gate and Jenkins webhook/integration before claiming pipeline enforcement.

### Nexus

1. Open http://localhost:8081.
2. If requested, read the initial password on EC2:

   ```bash
   docker exec devops-learning-nexus-1 cat /nexus-data/admin.password
   ```

3. Login as admin and **immediately change** the initial password.
4. Configure a Maven-hosted repository and a scoped CI publish account before publishing application artifacts.
5. Inside this Compose network, use `http://nexus:8081`; do not substitute `localhost` in a Jenkins container.

### Grafana

1. Open http://localhost:3000.
2. Admin username: `admin`. The initial generated password is in your local protected `devops-tools/.env` as `GRAFANA_ADMIN_PASSWORD`. Read it privately on EC2 and avoid pasting it into chats.
3. Check **Connections → Data sources → Prometheus**; preprovisioned URL is `http://prometheus:9090`.
4. The baseline `main` provisioned **Prometheus only**. For Loki, add a Grafana data source manually (`http://loki:3100`) **or** merge the Loki datasource update from [PR #2](https://github.com/sreeharinath1/toolkit/pull/2), if it is still outstanding.
5. Check **Explore** and dashboards. Grafana login/health alone does **not** prove ingestion, alert delivery or that dashboards exist.

### Shared network / correct internal addresses

Use these URLs when one container communicates with another:

```text
Jenkins → SonarQube       http://sonarqube:9000
Jenkins → Nexus           http://nexus:8081
Grafana → Prometheus      http://prometheus:9090
Grafana → Loki            http://loki:3100
Prometheus → Alertmanager http://alertmanager:9093
```

A container's own `localhost` is **not** another container and is **not** your EC2 host.

## 9. Health and readiness tests

Run on EC2:

```bash
cd /root/toolkit/devops-tools

docker-compose -f compose.yaml ps -a

# Jenkins login: expected HTTP 200 after initialization
curl -sS -o /dev/null -w 'Jenkins HTTP: %{http_code}\n' \
  http://127.0.0.1:8080/login

# SonarQube: expected JSON "status":"UP"
curl -sS http://127.0.0.1:9000/api/system/status

# Nexus: expected HTTP 200 when ready
curl -sS -o /dev/null -w 'Nexus HTTP: %{http_code}\n' \
  http://127.0.0.1:8081/service/rest/v1/status

# Grafana: expected JSON with "database":"ok"
curl -sS http://127.0.0.1:3000/api/health

# Prometheus: expected "Prometheus Server is Ready."
curl -sS http://127.0.0.1:9090/-/ready

# Loki: expected "ready"
curl -sS http://127.0.0.1:3100/ready

# Additional diagnostics
docker stats --no-stream
df -h /
```

**Do not confuse** Docker `Up` (process exists), Docker `healthy` (configured healthcheck passes), HTTP `200` (endpoint responds), SonarQube `UP` (app readiness), and an **end-to-end working pipeline** (not yet delivered). Validate each level.

## 10. Troubleshooting common real EC2 errors

### A. `Missing docker` from `bash scripts/preflight.sh`

Docker Engine is not installed or not on `PATH`. On Amazon Linux 2023, install Docker, enable the service, and rerun `docker info`. Follow Section 4.

### B. `docker compose version` fails but `docker-compose version` works

You installed the **standalone** Compose binary, not the Docker CLI plugin. That is fine. Use `docker-compose -f compose.yaml ...` throughout. The provided helper scripts currently assume plugin syntax and may need adaptation.

### C. `Found multiple config files` warning

The repo includes both `compose.yaml` and legacy `docker-compose.yml`. Always specify:

```bash
docker-compose -f compose.yaml ps -a
```

### D. Loki restarts: `mkdir /loki/chunks: permission denied`

**Cause observed on EC2:** Loki 3.6.0 runs under UID `10001` but the **new named Docker volume** was owned by root.

**Manual repair (only the dedicated Loki volume, no data removal):**

```bash
cd /root/toolkit/devops-tools
docker-compose -f compose.yaml stop loki

# Verify the image user before setting ownership:
docker image inspect grafana/loki:3.6.0 \
  --format '{{.Config.User}}'
# Tested image printed 10001.

docker run --rm --user 0 \
  -v devops-learning_loki_data:/loki \
  busybox:1.37 chown -R 10001:10001 /loki

docker-compose -f compose.yaml --profile logging up -d --no-deps loki
curl -i http://127.0.0.1:3100/ready
```

Expected final state: `HTTP/1.1 200 OK`, body `ready`.

A short `503` can occur while ingesters/rings initialize. Check current logs and retry readiness before changing anything else. **Do not run `down -v`.**

**Permanent fix:** [PR #2 — Loki named-volume initializer and Grafana Loki data source](https://github.com/sreeharinath1/toolkit/pull/2). If that PR is merged and the host has pulled its code, Compose can initialize the volume automatically; the manual repair above is for the baseline configuration/older checkouts.

### E. SonarQube restarts / API empty reply

**Observed logs:** `Elasticsearch bootstrap check failure: vm.max_map_count [65530] too low`. SonarQube could not reach `UP`.

```bash
sudo sysctl -w vm.max_map_count=524288
echo 'vm.max_map_count=524288' | sudo tee /etc/sysctl.d/99-sonarqube.conf
sudo sysctl --system
sysctl vm.max_map_count

docker-compose -f compose.yaml restart sonarqube
docker exec devops-learning-sonarqube-1 \
  cat /proc/sys/vm/max_map_count

curl -sS -i http://127.0.0.1:9000/api/system/status
docker-compose -f compose.yaml logs --tail=100 sonarqube
```

The tested EC2 host reached `{"status":"UP"}` with restart count `0` after the kernel fix. Watch the log for actual bootstrap errors if a new image version behaves differently.

### F. Jenkins or Nexus returns 503 / connection refused

First boot may initialize plugins or repositories. Inspect logs, server memory, port mappings and Docker restarts:

```bash
docker-compose -f compose.yaml ps -a
docker-compose -f compose.yaml logs --tail=100 jenkins
docker-compose -f compose.yaml logs --tail=100 nexus
docker stats --no-stream
```

Do not reset/remove persistent volumes as a first troubleshooting step.

### G. Can't open tools through the EC2 public IP

**Expected**, because port mappings are `127.0.0.1:PORT`. Use the SSH tunnel from Section 7. Avoid changing `BIND_IP` to `0.0.0.0` on an Internet-facing instance.

### H. Grafana shows no container or Kubernetes logs

- Loki `/ready` passing proves backend readiness, **not ingestion**.
- Alloy must read the Docker socket and forward to Loki; check `docker-compose -f compose.yaml logs alloy`.
- Add/configure Grafana's Loki data source and test it.
- **Existing Kubernetes logs are not magically collected** by this EC2 Alloy setup; add approved in-cluster log collection separately.

### I. Monitoring shows `DOWN` targets

Blackbox probes Jenkins, SonarQube and Nexus; targets may show DOWN when those profiles are not running. Check Prometheus **Status → Targets**; update scrape configs if you change the profile mix.

## 11. Project files and folder map

```text
toolkit/
├── README.md                           # This complete runbook
├── .gitignore                          # Secrets and local data ignored
├── .github/workflows/
│   └── validate-toolkit.yml            # Static GitHub Actions checks
├── devops-tools/
│   ├── compose.yaml                    # CURRENT Docker Compose stack
│   ├── docker-compose.yml              # OLD stack, historical reference
│   ├── .env.example                    # Safe templates, never real passwords
│   ├── scripts/
│   │   ├── bootstrap.sh                # Create private .env once
│   │   ├── preflight.sh                # Checks host (plugin syntax)
│   │   ├── check.sh                    # Status (plugin syntax)
│   │   ├── images.sh                   # Show/pull configured images
│   │   ├── validate.py                 # Static assertions (needs PyYAML)
│   │   └── reset-fresh-lab.sh          # DESTRUCTIVE; explicit confirmation
│   ├── monitoring/
│   │   ├── prometheus.yml              # Metrics targets
│   │   ├── alerts.yml                  # Sample alert rules
│   │   ├── alertmanager.yml            # Placeholder receiver
│   │   ├── blackbox.yml                # HTTP probes
│   │   └── grafana/provisioning/       # Data-source configuration
│   ├── logging/
│   │   ├── loki.yml                    # Loki storage config
│   │   └── config.alloy                # Docker log collection
│   ├── examples/Jenkinsfile            # STARTER only
│   ├── jenkins/plugins.txt             # Plugin suggestions
│   ├── docs/
│   │   ├── K8S-INTEGRATION.md
│   │   ├── LEGACY-NOTES.md
│   │   └── RELEASE-CHECKLIST.md
│   ├── vault-*.hcl, fluent.conf,       # Historical components
│   │   prometheus.yml
│   └── fluentd-pos/
└── scripts/push-to-github.sh           # Optional local Git workflow
```

Full details: [Kubernetes connection guide](devops-tools/docs/K8S-INTEGRATION.md) · [Legacy comparison](devops-tools/docs/LEGACY-NOTES.md) · [Release checklist](devops-tools/docs/RELEASE-CHECKLIST.md)

## 12. CI/CD and Kubernetes integration roadmap

**This section is a plan, not a report of completed integration.**

| Phase | Goal | Current state |
|---|---|---|
| 1 | Compose lab + tool endpoints | Core tool services reported working on EC2 |
| 2 | Complete admin onboarding | Requires browser setup |
| 3 | Configure Jenkins agents with JDK/Maven | Pending |
| 4 | Connect application GitHub repo and webhook | Pending |
| 5 | Maven unit tests + JUnit reports | Starter template only |
| 6 | Jenkins → SonarQube scan + enforced Quality Gate | Pending |
| 7 | Trivy image/filesystem scan + threshold | Pending |
| 8 | Publish artifacts to Nexus and Docker images to registry | Pending |
| 9 | Helm chart and restricted deployment credentials | Pending |
| 10 | Deploy/rollback test on **existing** Kubernetes cluster | Pending |
| 11 | Add Kubernetes metrics/logs and actionable alerts | Pending |
| 12 | Run and record end-to-end acceptance tests | Pending |

Implementation rules:

- **No second Kubernetes cluster.** Use the existing cluster, a dedicated namespace and least-privilege identities.
- Do not put a cluster-admin kubeconfig into Jenkins or this repository.
- For Jenkins Kubernetes agents, configure the plugin and scoped namespace access separately.
- Deploy only after tests/scans/quality gates; consider `helm upgrade --install --atomic --wait` with correct charts, values, image digest, approvals and rollback plan.
- Current `examples/Jenkinsfile` has a disabled Helm stage (`when { expression { return false } }`), a placeholder scan stage and needs a real application with `pom.xml`.
- Prometheus currently scrapes **local Compose exporters**. Cluster monitoring needs a separate secure integration; it is not configured by this README.

## 13. Security, data and cost precautions

1. **Rotate Jenkins and Nexus admin credentials immediately.** Their initial unlock/bootstrap passwords were pasted into a prior support conversation. Treat those initial values as compromised; create/change administrator credentials through each application's setup. Never publish them in README, commits or logs.
2. Keep individual tool UI ports loopback-only by default. If you enable public-IP dashboard access, retain Basic Authentication and restrict TCP `8765` to your own IP (/32); prefer an SSH tunnel, VPN or HTTPS reverse proxy. Lock down port `22` to trusted IPs.
3. The Docker daemon/socket grants powerful host-level capabilities. Alloy mounts `/var/run/docker.sock`; cAdvisor runs privileged; both need an isolated trusted lab host.
4. Vault dev mode is **not** persistent secure HA secret storage. Do not store real secrets or expose its port.
5. Optional sample Elasticsearch disables its own security; not for Internet-facing deployment.
6. `.env` must be protected (mode `0600`) and excluded from Git, backups shared publicly and screenshots.
7. Named volumes persist when containers stop; they may grow or fill the EC2 disk. Schedule appropriate snapshots/backups if lab data matters.
8. Use `docker system df` and `df -h /` to track disk. Do not run bulk prune commands or `docker-compose ... down -v` unless you understand exactly what will be removed.
9. Floating image tags must be pinned to verified digests for reproducibility and reviewed before upgrades.
10. EC2/EBS usage incurs AWS charges even when you are just learning; stop resources deliberately when not needed, while considering public IP/EBS charges.

## 14. Current limitations and next milestones

**The project is an operational learning lab, not a finished one-click enterprise DevOps platform.**

- The GitHub validation workflow tests YAML/Compose syntax; **it does not** run live EC2 or Kubernetes deployment tests.
- The 16 listed services are Compose definitions; optional Vault/ELK/Trivy profiles have not been demonstrated as operational on the user's EC2.
- Jenkins plugin recommendations and example Jenkinsfile are **not** a turnkey working Maven/Jenkins/SonarQube/K8s build.
- GitHub webhook, artifact registry publishing, proper SonarQube quality gate, Trivy build gates and Helm release pipeline still require real application integration.
- Alertmanager uses a placeholder receiver; no email/Slack alert delivery is configured.
- Grafana's initial provisioned datasource is Prometheus; add Loki explicitly or merge the separately proposed logging fix.
- Metrics/logging coverage of the **existing Kubernetes cluster** is not installed or verified.
- Live performance, failure recovery, upgrades, backup/restore, secrets hygiene and image-vulnerability acceptance all need further testing.

**Recommended next working session:** confirm UI onboarding, install/configure Jenkins Maven agent and SonarQube integration, run one small real Java application's build from GitHub, then enforce scan gates and connect to your existing Kubernetes cluster.

---

**Maintainer:** [sreeharinath1](https://github.com/sreeharinath1)  
**Primary file for this lab:** `devops-tools/compose.yaml`  
**Do not expose administration services publicly or delete volumes while troubleshooting.**


## 15. Web Control Center — live service and configuration management

The authenticated dashboard in `devops-tools/dashboard/` is the control plane for the learning stack. It provides a responsive overview, service-group controls, individual Start/Stop buttons, and configuration sections for network settings, service ports, credentials and image tags.

On EC2:

```bash
cd /home/ec2-user/toolkit
git pull --ff-only origin main
cd devops-tools
chmod +x dashboard/start.sh
./dashboard/start.sh
```

On first launch, copy the generated dashboard password from the terminal. Sign in as `admin`. Default address: `http://YOUR_EC2_PUBLIC_IP:8765` (dashboard bind `0.0.0.0`). Restrict TCP 8765 in the EC2 Security Group to your own public IP (/32), never the whole Internet. Plain HTTP does not encrypt credentials; use SSH tunnel, VPN or HTTPS reverse proxy on untrusted networks.

### Live configuration

- Change host-side service ports from Configuration. Running affected services are automatically recreated with the new port mapping; stopped services use the new value on next start. Named volumes are retained.
- Changing tool bind address recreates running services that publish ports.
- Dashboard bind and dashboard port changes restart the dashboard listener automatically; reconnect using the new address.
- Grafana and SonarDB passwords are rotated live when their containers are running. Vault dev-token changes recreate Vault and reset its development state.
- Image tags are saved to .env and used on the next container recreation; image pulls are not automatic.

The dashboard creates .env from .env.example, generates strong secrets and writes it with permissions 0600. Never commit or share .env. Keep individual tool web UIs loopback-bound (BIND_IP=127.0.0.1) unless direct access is required; if enabling 0.0.0.0, restrict each exposed port in the EC2 Security Group to your own IP.

See [Dashboard operations and troubleshooting](devops-tools/dashboard/README.md) for full port mapping, recovery steps, credential behavior, and security guidance.

The existing Compose profiles isolate tool groups. Keeping one Compose project preserves shared networking, dependencies and named volumes; the dashboard starts only selected services rather than launching every tool.