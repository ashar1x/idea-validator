#!/usr/bin/env bash
set -euo pipefail
TAG="${1:?usage: push_images.sh <tag>}"
for image in gateway verdict orchestrator profile scouts tools kb analyst ideation validators scorer critic agentops; do
  docker build -f "services/$image/Dockerfile" -t "registry/$image:$TAG" .
  docker push "registry/$image:$TAG"
done
