#!/usr/bin/env bash
set -euo pipefail
kubectl get pods -n idea-validator
curl --fail --silent "http://gateway.idea-validator.svc.cluster.local:8000/health"
curl --fail --silent "http://verdict.idea-validator.svc.cluster.local:8000/ready"
