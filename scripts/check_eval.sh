#!/usr/bin/env bash
set -euo pipefail
kubectl wait --for=condition=complete job/eval -n idea-validator --timeout=600s
kubectl logs job/eval -n idea-validator | tail -40
