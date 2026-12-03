#!/usr/bin/env bash
# Build one image per module. The module list comes from services/*/Dockerfile,
# so a new module cannot be forgotten here.
set -euo pipefail

TAG="${1:-$(git rev-parse --short HEAD)}"
PREFIX="${2:-registry}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

modules="$(python - <<'PY' | tr -d '\r'
from pathlib import Path
print("\n".join(sorted(path.parent.name for path in Path("services").glob("*/Dockerfile"))))
PY
)"

for module in $modules; do
  image="${PREFIX}/${module}:${TAG}"
  echo "==> build ${image}"
  docker build --pull -f "services/${module}/Dockerfile" -t "$image" .
done

echo "built $(echo "$modules" | wc -w) images at tag ${TAG} under ${PREFIX}"
