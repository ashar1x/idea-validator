#!/usr/bin/env bash
# Roll back one workload, or every application workload, to the previous revision.
# Usage: rollback_k8s.sh [all|gateway|verdict|tool-layer|...]
set -euo pipefail

TARGET="${1:-all}"
NAMESPACE="idea-validator"

undo() {
  local workload="$1"
  echo "==> rollout history deploy/${workload}"
  kubectl rollout history "deploy/${workload}" -n "$NAMESPACE"
  echo "==> rollout undo deploy/${workload}"
  kubectl rollout undo "deploy/${workload}" -n "$NAMESPACE"
  kubectl rollout status "deploy/${workload}" -n "$NAMESPACE" --timeout=180s
}

if [ "$TARGET" = "all" ]; then
  for workload in gateway verdict tool-layer orchestrator profile scouts kb analyst ideation \
    validators scorer critic agentops; do
    undo "$workload"
  done
else
  undo "$TARGET"
fi

echo "rollback complete for ${TARGET}"
