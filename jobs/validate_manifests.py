"""Fail CI if any Kubernetes manifest is empty or missing apiVersion/kind."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

root = Path(__file__).resolve().parents[1] / "k8s"
errors: list[str] = []
for path in sorted(root.glob("*.yaml")):
    try:
        docs = [doc for doc in yaml.safe_load_all(path.read_text(encoding="utf-8")) if doc]
    except yaml.YAMLError as exc:
        errors.append(f"{path.name}: invalid YAML: {exc}")
        continue
    if not docs:
        errors.append(f"{path.name}: no objects")
    for doc in docs:
        if "apiVersion" not in doc or "kind" not in doc:
            errors.append(f"{path.name}: object missing apiVersion/kind")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print(f"validated {len(list(root.glob('*.yaml')))} manifest files")
