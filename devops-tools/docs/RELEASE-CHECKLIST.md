# Learning lab release checklist

- [ ] Docker Compose syntax validated: `docker compose -f compose.yaml config --quiet`.
- [ ] Every image resolves for EC2 CPU architecture (via `docker buildx imagetools inspect` or a trial pull).
- [ ] Local .env generated only on target host and ignored by Git.
- [ ] EC2 security group limits SSH to trusted sources; admin UIs bind localhost.
- [ ] Containers running/healthy: `docker compose ps`, `docker compose logs`.
- [ ] Prometheus targets up; Grafana dashboards and datasource working.
- [ ] Loki logs flowing; optional ELK started with sufficient resources.
- [ ] Jenkins checkout → unit test → SonarQube gate → Trivy scan → publish → existing K8s deployment configured and run end to end.
- [ ] Alertmanager receiver configured, not merely sample default.
- [ ] SonarQube/Nexus first-run steps completed.
- [ ] Existing cluster unaffected; no old volumes modified.
