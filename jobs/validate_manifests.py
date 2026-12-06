"""Fail CI when the delivery manifests drift away from the modules.

M14 promises one image per module, a Kubernetes Deployment and Service for each
module, health probes and a non-root container. This script is the cheap,
repeatable proof of that promise: it compares ``services/*/Dockerfile`` with the
manifests in ``k8s/`` and with ``docker-compose.yml``.

It needs no cluster and no Docker daemon, so it runs in every pull request.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
K8S_DIR = ROOT / "k8s"
SERVICES_DIR = ROOT / "services"
COMPOSE_PATH = ROOT / "docker-compose.yml"
NAMESPACE = "idea-validator"
REGISTRY = "registry"

# The tool layer module is called ``tools`` but the workload is ``tool-layer``.
DEPLOYMENT_MODULE = {"tool-layer": "tools"}
# Infrastructure workloads that are not application modules.
INFRA_DEPLOYMENTS = {"redis"}
INFRA_SERVICES = INFRA_DEPLOYMENTS | {"postgres"}


def module_dirs(services_dir: Path = SERVICES_DIR) -> list[str]:
    """Module directory names that have a Dockerfile."""
    return sorted(
        path.name for path in services_dir.iterdir() if path.is_dir() and (path / "Dockerfile").is_file()
    )


def deployment_name(module: str) -> str:
    for name, mapped in DEPLOYMENT_MODULE.items():
        if mapped == module:
            return name
    return module


def module_for_deployment(name: str) -> str:
    return DEPLOYMENT_MODULE.get(name, name)


def load_documents(k8s_dir: Path = K8S_DIR) -> list[tuple[str, dict[str, Any]]]:
    """Every non-empty YAML object, paired with its source file name."""
    documents: list[tuple[str, dict[str, Any]]] = []
    for path in sorted(k8s_dir.glob("*.yaml")):
        for index, doc in enumerate(yaml.safe_load_all(path.read_text(encoding="utf-8"))):
            if doc is None:
                continue
            if not isinstance(doc, dict):
                raise ValueError(f"{path.name}: object {index} is not a mapping")
            documents.append((path.name, doc))
    return documents


def _get(doc: Any, *keys: str) -> Any:
    current = doc
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _containers(doc: dict[str, Any]) -> list[dict[str, Any]]:
    containers = _get(doc, "spec", "template", "spec", "containers")
    if not isinstance(containers, list):
        return []
    return [item for item in containers if isinstance(item, dict)]


def _image_of(doc: dict[str, Any]) -> str:
    containers = _containers(doc)
    image = containers[0].get("image") if containers else None
    return image if isinstance(image, str) else ""


def _selector_app(doc: dict[str, Any]) -> str:
    value = _get(doc, "spec", "selector", "matchLabels", "app")
    return value if isinstance(value, str) else ""


def _pod_app(doc: dict[str, Any]) -> str:
    value = _get(doc, "spec", "template", "metadata", "labels", "app")
    return value if isinstance(value, str) else ""


def validate_documents(
    documents: list[tuple[str, dict[str, Any]]], modules: list[str]
) -> list[str]:
    """Return every contract violation, without touching the filesystem."""
    errors: list[str] = []
    deployments: dict[str, tuple[str, dict[str, Any]]] = {}
    services: dict[str, tuple[str, dict[str, Any]]] = {}
    statefulsets: set[str] = set()
    cronjobs: list[dict[str, Any]] = []
    config_maps: dict[str, dict[str, Any]] = {}
    network_policies: set[str] = set()

    for filename, doc in documents:
        kind = doc.get("kind")
        name = _get(doc, "metadata", "name")
        if not doc.get("apiVersion") or not kind:
            errors.append(f"{filename}: object missing apiVersion/kind")
            continue
        if not isinstance(name, str) or not name:
            errors.append(f"{filename}: {kind} is missing metadata.name")
            continue

        # Every namespaced object must land in the one namespace; Namespace itself
        # is cluster scoped.
        if kind != "Namespace" and _get(doc, "metadata", "namespace") != NAMESPACE:
            errors.append(f"{filename}: {kind}/{name} is not in namespace {NAMESPACE}")

        if kind == "Deployment":
            if name in deployments:
                errors.append(f"{filename}: duplicate Deployment/{name}")
            deployments[name] = (filename, doc)
        elif kind == "Service":
            if name in services:
                errors.append(f"{filename}: duplicate Service/{name}")
            services[name] = (filename, doc)
        elif kind == "StatefulSet":
            statefulsets.add(name)
        elif kind == "CronJob":
            cronjobs.append(doc)
        elif kind == "ConfigMap":
            config_maps[name] = doc
        elif kind == "NetworkPolicy":
            network_policies.add(name)

    expected = {deployment_name(module) for module in modules}
    known = expected | INFRA_DEPLOYMENTS

    for missing in sorted(expected - set(deployments)):
        errors.append(f"no Deployment for module workload {missing}")
    for extra in sorted(set(deployments) - known):
        errors.append(f"Deployment/{extra} has no matching module in services/")

    for module in modules:
        workload = deployment_name(module)
        entry = deployments.get(workload)
        if entry is None:
            continue
        filename, doc = entry

        image = _image_of(doc)
        prefix = f"{REGISTRY}/{module}:"
        if not image.startswith(prefix) or not image[len(prefix) :]:
            errors.append(
                f"{filename}: Deployment/{workload} image must be {prefix}<tag>, got {image!r}"
            )

        first = _containers(doc)
        if not first:
            errors.append(f"{filename}: Deployment/{workload} has no container")
            continue
        container = first[0]
        for probe in ("readinessProbe", "livenessProbe"):
            if not isinstance(container.get(probe), dict):
                errors.append(f"{filename}: Deployment/{workload} is missing {probe}")
        if _get(container, "securityContext", "runAsNonRoot") is not True:
            errors.append(f"{filename}: Deployment/{workload} must set runAsNonRoot: true")

        if _selector_app(doc) != workload:
            errors.append(f"{filename}: Deployment/{workload} selector.app must be {workload}")

        service = services.get(workload)
        if service is None:
            errors.append(f"no Service for workload {workload}")
        else:
            service_file, service_doc = service
            if _get(service_doc, "spec", "selector", "app") != _pod_app(doc):
                errors.append(
                    f"{service_file}: Service/{workload} selector does not match the pod labels"
                )

    for name in sorted(set(services) - (expected | INFRA_SERVICES)):
        errors.append(f"Service/{name} has no matching module in services/")

    if "postgres" not in statefulsets:
        errors.append("no StatefulSet for postgres")
    if "redis" not in deployments:
        errors.append("no Deployment for redis")

    if len(cronjobs) < 2:
        errors.append(f"expected at least 2 CronJobs, found {len(cronjobs)}")
    for index, cronjob in enumerate(cronjobs):
        if not _get(cronjob, "spec", "schedule"):
            errors.append(f"CronJob #{index + 1} has no schedule")

    verdict_config = config_maps.get("verdict-config")
    if verdict_config is None:
        errors.append("no ConfigMap named verdict-config")
    else:
        data = verdict_config.get("data")
        for key in ("T_go", "T_no"):
            if not isinstance(data, dict) or key not in data:
                errors.append(f"ConfigMap/verdict-config is missing {key}")

    if "allow-tool-layer-internet" not in network_policies:
        errors.append("no NetworkPolicy named allow-tool-layer-internet")
    if "default-deny-egress" not in network_policies:
        errors.append("no NetworkPolicy named default-deny-egress")

    for name, (filename, doc) in sorted(deployments.items()):
        replicas = _get(doc, "spec", "replicas")
        if not isinstance(replicas, int) or replicas < 1:
            errors.append(f"{filename}: Deployment/{name} needs at least one replica")

    return errors


def validate_hpa(documents: list[tuple[str, dict[str, Any]]]) -> list[str]:
    errors: list[str] = []
    deployment_names = {
        str(_get(doc, "metadata", "name"))
        for _, doc in documents
        if doc.get("kind") == "Deployment"
    }
    for filename, doc in documents:
        if doc.get("kind") != "HorizontalPodAutoscaler":
            continue
        target = _get(doc, "spec", "scaleTargetRef", "name")
        if target not in deployment_names:
            errors.append(f"{filename}: HPA targets unknown Deployment/{target}")
    return errors


def validate_dockerfiles(modules: list[str], services_dir: Path = SERVICES_DIR) -> list[str]:
    errors: list[str] = []
    for module in modules:
        dockerfile = services_dir / module / "Dockerfile"
        text = dockerfile.read_text(encoding="utf-8")
        if f"COPY services/{module}/" not in text:
            errors.append(f"{module}/Dockerfile does not copy its own module")
        if "USER app" not in text:
            errors.append(f"{module}/Dockerfile does not run as the non-root app user")
        expected = f"services.{module}.src.main:app"
        if expected not in text:
            errors.append(f"{module}/Dockerfile does not start {expected}")
    return errors


def validate_compose(modules: list[str], compose_path: Path = COMPOSE_PATH) -> list[str]:
    data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("services"), dict):
        return [f"{compose_path.name}: no services mapping"]
    built = {
        _get(service, "build", "dockerfile")
        for service in data["services"].values()
        if isinstance(service, dict)
    }
    errors: list[str] = []
    for module in modules:
        dockerfile = f"services/{module}/Dockerfile"
        if dockerfile not in built:
            errors.append(f"{compose_path.name}: no build entry for {dockerfile}")
    return errors


def validate(
    k8s_dir: Path = K8S_DIR,
    services_dir: Path = SERVICES_DIR,
    compose_path: Path = COMPOSE_PATH,
) -> list[str]:
    modules = module_dirs(services_dir)
    if not modules:
        return [f"{services_dir}: no module directories with a Dockerfile"]
    documents = load_documents(k8s_dir)
    return [
        *validate_documents(documents, modules),
        *validate_hpa(documents),
        *validate_dockerfiles(modules, services_dir),
        *validate_compose(modules, compose_path),
    ]


def main() -> int:
    modules = module_dirs()
    errors = validate()
    if errors:
        print("\n".join(errors))
        return 1
    documents = load_documents()
    deployments = [doc for _, doc in documents if doc.get("kind") == "Deployment"]
    services = [doc for _, doc in documents if doc.get("kind") == "Service"]
    print(
        f"validated {len(modules)} modules against {len(deployments)} Deployments, "
        f"{len(services)} Services and {len(list(K8S_DIR.glob('*.yaml')))} manifest files"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
