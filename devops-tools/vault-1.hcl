ui = true
disable_mlock = true

api_addr     = "http://vault-1:8200"
cluster_addr = "http://vault-1:8201"

# ✅ AWS KMS Auto Unseal
seal "awskms" {
  region     = "ap-south-1"
  kms_key_id = "arn:aws:kms:ap-south-1:311937350775:key/d46cc922-05a2-44ea-a28f-cb032b424ec2"
}

# ✅ Raft Storage
storage "raft" {
  path    = "/vault/data"
  node_id = "vault-1"

  retry_join {
    leader_api_addr = "http://vault-1:8200"
  }
  retry_join {
    leader_api_addr = "http://vault-2:8200"
  }
  retry_join {
    leader_api_addr = "http://vault-3:8200"
  }
}

# ✅ Listener (VERY IMPORTANT for Prometheus)
listener "tcp" {
  address     = "0.0.0.0:8200"
  tls_disable = 1

  telemetry {
    unauthenticated_metrics_access = true
  }
}

# ✅ Global Telemetry
telemetry {
  prometheus_retention_time = "30s"
  disable_hostname = true
}
