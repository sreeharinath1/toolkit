# Historical repository and new learning lab

The original repo uses Jenkins, SonarQube/PG14, JFrog Artifactory OSS/PG14, 3 Vault Raft nodes + AWS KMS, Prometheus, Grafana, Elasticsearch/Kibana 7.17, Fluentd.

This upgrade introduces a **separate** Docker Compose project `devops-learning` with new named volumes. It does not reuse old database storage. It selects Nexus for Maven artifacts and Loki/Alloy for logs. Original Compose and configurations remain in `devops-tools/docker-compose.yml` and related files for historical labs.

Follow-up: opt-in Vault HA, full Jenkins K8s agent integration, Trivy quality gates, release approvals, real deployment Helm chart, registry and tested alert delivery.
