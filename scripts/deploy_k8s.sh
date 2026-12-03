#!/usr/bin/env bash
# Apply the platform manifests and roll every workload onto one image tag.
# Safe to re-run: kubectl apply and kubectl set image are idempotent.
set -euo pipefail

TAG="${1:?usage: deploy_k8s.sh <tag>}"
NAMESPACE="idea-validator"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/statefulsets.yaml
kubectl apply -f k8s/deployments.yaml
kubectl apply -f k8s/deployments-other.yaml
kubectl apply -f k8s/services.yaml
kubectl apply -f k8s/hpa.yaml
kubectl apply -f k8s/networkpolicy.yaml
kubectl apply -f k8s/cronjobs.yaml

modules="$(python - <<'PY' | tr -d '\r'
from pathlib import Path
print("\n".join(sorted(path.parent.name for path in Path("services").glob("*/Dockerfile"))))
PY
)"

for module in $modules; do
  workload="$module"
  if [ "$module" = "tools" ]; then
    workload="tool-layer"
  fi
  echo "==> set ${workload} to registry/${module}:${TAG}"
  kubectl set image "deploy/${workload}" "${workload}=registry/${module}:${TAG}" -n "$NAMESPACE"
done

kubectl rollout status statefulset/postgres -n "$NAMESPACE" --timeout=180s
kubectl rollout status deploy/redis -n "$NAMESPACE" --timeout=120s
for module in $modules; do
  workload="$module"
  if [ "$module" = "tools" ]; then
    workload="tool-layer"
  fi
  echo "==> wait for ${workload}"
  kubectl rollout status "deploy/${workload}" -n "$NAMESPACE" --timeout=180s
done

echo "deployed ${TAG} to ${NAMESPACE}"
