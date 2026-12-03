#!/usr/bin/env bash
# Push the images that build_images.sh already built. No rebuild here.
set -euo pipefail

TAG="${1:?usage: push_images.sh <tag> [prefix]}"
PREFIX="${2:-registry}"

modules="$(python - <<'PY' | tr -d '\r'
from pathlib import Path
print("\n".join(sorted(path.parent.name for path in Path("services").glob("*/Dockerfile"))))
PY
)"

for module in $modules; do
  image="${PREFIX}/${module}:${TAG}"
  echo "==> push ${image}"
  docker push "$image"
done

echo "pushed $(echo "$modules" | wc -w) images at tag ${TAG} under ${PREFIX}"
