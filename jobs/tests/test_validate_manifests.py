"""Tests for the M14 manifest contract checker."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from jobs.validate_manifests import (
    module_dirs,
    load_documents,
    validate,
    validate_compose,
    validate_documents,
)


def _docs() -> list[tuple[str, dict[str, Any]]]:
    return load_documents()


def _find(documents: list[tuple[str, dict[str, Any]]], kind: str, name: str) -> dict[str, Any]:
    for _, doc in documents:
        if doc.get("kind") == kind and doc.get("metadata", {}).get("name") == name:
            return doc
    raise AssertionError(f"{kind}/{name} not found")


def test_repository_manifests_are_consistent() -> None:
    assert validate() == []


def test_every_module_has_a_dockerfile() -> None:
    assert len(module_dirs()) == 13


def test_untagged_registry_image_is_rejected() -> None:
    documents = _docs()
    gateway = _find(documents, "Deployment", "gateway")
    gateway["spec"]["template"]["spec"]["containers"][0]["image"] = "registry/"
    errors = validate_documents(documents, module_dirs())
    assert any("Deployment/gateway image must be registry/gateway:<tag>" in error for error in errors)


def test_missing_readiness_probe_is_rejected() -> None:
    documents = _docs()
    verdict = _find(documents, "Deployment", "verdict")
    del verdict["spec"]["template"]["spec"]["containers"][0]["readinessProbe"]
    errors = validate_documents(documents, module_dirs())
    assert any("Deployment/verdict is missing readinessProbe" in error for error in errors)


def test_root_container_is_rejected() -> None:
    documents = _docs()
    critic = _find(documents, "Deployment", "critic")
    critic["spec"]["template"]["spec"]["containers"][0]["securityContext"]["runAsNonRoot"] = False
    errors = validate_documents(documents, module_dirs())
    assert any("Deployment/critic must set runAsNonRoot" in error for error in errors)


def test_service_must_select_its_deployment() -> None:
    documents = _docs()
    analyst = _find(documents, "Service", "analyst")
    analyst["spec"]["selector"]["app"] = "wrong"
    errors = validate_documents(documents, module_dirs())
    assert any("Service/analyst selector does not match" in error for error in errors)


def test_module_without_a_deployment_is_rejected() -> None:
    documents = [
        (name, doc)
        for name, doc in _docs()
        if not (doc.get("kind") == "Deployment" and doc.get("metadata", {}).get("name") == "critic")
    ]
    errors = validate_documents(documents, module_dirs())
    assert any("no Deployment for module workload critic" in error for error in errors)


def test_compose_must_build_every_module(tmp_path: Path) -> None:
    compose = tmp_path / "docker-compose.yml"
    compose.write_text(
        "services:\n  gateway:\n    build: { dockerfile: services/gateway/Dockerfile }\n",
        encoding="utf-8",
    )
    errors = validate_compose(module_dirs(), compose)
    assert any("services/verdict/Dockerfile" in error for error in errors)


def test_validation_does_not_mutate_input() -> None:
    documents = _docs()
    before = copy.deepcopy(documents)
    validate_documents(documents, module_dirs())
    assert documents == before
