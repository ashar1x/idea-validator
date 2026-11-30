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
docker compose up --build
pytest -q                                         # verdict + retrieval gates
ruff check . && mypy schemas services jobs
```

Services are reachable on `http://localhost:8000` via the gateway. Every service exposes `/health`, `/ready` and `/metrics`.

## Kubernetes

Choose a local cluster whose CNI enforces NetworkPolicy (Calico or Cilium).

```bash
kubectl apply -f k8s/
kubectl get pods -n idea-validator
kubectl rollout status deploy/gateway -n idea-validator
kubectl rollout undo deploy/gateway -n idea-validator
# NetworkPolicy test: non-M5 curl fails, M5 curl succeeds
```

CI: `.github/workflows/pr-checks.yml` runs on every PR and its checks are required on `main`. Jenkins (`Jenkinsfile`) builds, tags by commit SHA, deploys and runs nightly evaluation.

## Status

Thin end-to-end scaffold: contracts, deterministic verdict engine with unit tests, all service skeletons with health/ready, Dockerfiles, compose, CI, Jenkins and Kubernetes manifests. Module implementations are filled in per `docs/COMMIT_PLAN.md`.
