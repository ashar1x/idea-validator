#!/usr/bin/env bash
# Run from inside the cluster (or a Jenkins agent with cluster DNS). It execs
# into the gateway pod, so the check proves service DNS and the NetworkPolicy
# allow in-namespace traffic, not just that a host can reach a port-forward.
set -euo pipefail

NAMESPACE="idea-validator"
kubectl get pods -n "$NAMESPACE"

check() {
  local workload="$1"
  local path="$2"
  local url="http://${workload}.${NAMESPACE}.svc.cluster.local:8000${path}"
  echo "==> ${url}"
  kubectl exec -n "$NAMESPACE" deploy/gateway -- python -c "
import urllib.request
with urllib.request.urlopen('${url}', timeout=5) as response:
    print(response.status, response.read().decode()[:120])
"
}

check gateway /health
check verdict /ready
check orchestrator /ready
echo "smoke test passed"
