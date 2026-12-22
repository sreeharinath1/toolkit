# Existing Kubernetes integration (NO new cluster)

This toolkit runs on a standalone EC2 host. The existing Kubernetes cluster remains separate.

1. Keep kubeconfig and credentials OUT of Git and .env. Prefer short-lived tokens or OIDC and tightly scoped ServiceAccounts.
2. Configure Jenkins Kubernetes plugin; agents run in a dedicated namespace via WebSocket when suitable.
3. Create separate low-privilege service accounts for Jenkins build agents and release deployments. Avoid cluster-admin.
4. Deploy with Helm release charts, `helm upgrade --install --atomic --wait`, smoke tests and recorded image digests. Require approvals for production namespaces.
5. Monitor cluster using minimal in-cluster collectors with secure network/federation or remote_write. Never publicly expose the Kubernetes API, kube-state-metrics, or node-exporter.
6. Alert on deploy failures, pod readiness, error rates, node health; use TLS and authentication.

The included `examples/Jenkinsfile` is a **starter template** and deployment is disabled pending an actual app/chart and credentials.
