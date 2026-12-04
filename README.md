# Idea Generator with Go / No-Go

CS4032 Semester Project — National University of Computer and Emerging Sciences.

An interactive multi-agent system that proposes project ideas from public sources (Discover) and returns an evidence-backed **GO / PIVOT / NO-GO / INSUFFICIENT EVIDENCE** verdict (Validate). Models produce scores; the deterministic verdict engine (M11) decides.

## Team and work split

| Member | Roll no. | Owns |
|:--|:--|:--|
| Ashar | 24i-3072 | M1, M3, M7, M9, M11, M12, M13, M14 + report/platform + 11 screenshots |
| Aun | 24i-3068 | M2, M4, M5, M6, M6i, M8, M10, M10t + report/KB/fine-tuning + 11 screenshots |

The split is exactly 50/50 by module count, deliverables, commits and screenshots. See `docs/WORK_SPLIT.md`, `docs/HANDOFF_AUN.md`, `docs/COMMIT_PLAN.md` and `docs/SCREENSHOT_PLAN.md`. The contribution table in `docs/contribution-table.md` must match git history.

## Repository layout

```
schemas/     shared Pydantic contracts (change only in a joint PR)
config/      verdict weights, thresholds, budgets (ConfigMap in K8s)
rubrics/     six versioned dimension rubrics
services/    one directory + Dockerfile per module
jobs/        ingestion, fine-tuning, manifest validation
eval/        20 retrieval queries, labelled tuning set, fine-tuning comparison
k8s/         namespace, deployments, services, statefulsets, cronjobs, NetworkPolicy, HPA
docs/        work split, handoff, commit/screenshot plans, ADRs, AI log, contribution table
screenshots/ evidence with one-line captions
```

## Local development

```bash
python -m venv .venv && . .venv/Scripts/activate   # Windows
pip install -r requirements-dev.txt
cp .env.example .env                              # fill locally, never commit
python scripts/thin_slice_check.py                # thin slice, no Docker required
docker compose up --build                         # or run the stack in Docker
pytest -q                                         # unit + contract tests
ruff check . && mypy schemas services jobs
```

Services are reachable on `http://localhost:8000` via the gateway. Every service exposes `/health`, `/ready` and `/metrics`. See `docs/THIN_SLICE.md` for what runs today, which responses are fixture data, and how to explain each piece in the viva.

## Kubernetes

Choose a local cluster whose CNI enforces NetworkPolicy (Calico or Cilium).
Every module has a Deployment, a Service, health probes and a non-root
container. See `docs/PLATFORM.md` for the full runbook.

```bash
python jobs/validate_manifests.py                 # static contract, no cluster
./scripts/build_images.sh <tag> [prefix]          # one image per module
./scripts/push_images.sh <tag> [prefix]
./scripts/deploy_k8s.sh <tag> [prefix]            # apply, set all images, wait
kubectl get pods -n idea-validator
./scripts/smoke_test.sh                           # in-cluster DNS and probes
./scripts/rollback_k8s.sh gateway                 # kubectl rollout undo
# NetworkPolicy test: non-M5 curl fails, M5 curl succeeds
```

The optional `prefix` defaults to `registry`, the checked-in placeholder. Use
`localhost:5000` when pushing to a local registry. The Jenkins `IMAGE_PREFIX`
parameter passes the same value through all three stages.

CI: `.github/workflows/pr-checks.yml` runs on every PR and its checks are required on `main`. Jenkins (`Jenkinsfile`) promotes the merged commit: verify, build by commit SHA, push, deploy, wait for rollout, smoke, and roll back via the `ROLLBACK` parameter. A nightly timer adds the evaluation Job. `python jobs/validate_manifests.py` is the cluster-free proof that the delivery manifests still match the modules.

## Status

Working thin vertical slice: gateway → orchestrator → KB (fixture) → critic guardrails
→ four scorers (fixture recordings) → deterministic verdict engine → append-only trace,
with a verdict-card UI. Verified by `scripts/thin_slice_check.py` (also a CI step).
Contracts, Dockerfiles, compose, CI, Jenkins and Kubernetes manifests are in place;
modules beyond the slice are filled in per `docs/COMMIT_PLAN.md`. All retrieval and model
output in the slice is labelled FIXTURE data.
