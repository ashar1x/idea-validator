# CS4032 Semester Project — Work Division (Exactly 50/50)

Project: **Idea Generator with Go / No-Go**  
Members: **Ashar — 24i-3072**, **Aun — 24i-3068**

## 0. Split rule

The split is exact on both axes that are checked:

- **Module units:** 16 total (M1–M14 plus the two sub-modules M6i and M10t) → **8 each**.
- **Deliverable packs:** 4 packs → **2 each**.
- **Joint items:** 5 items → **co-owned by both** (co-authored commits / one commit per member on the same item).

Everything else (review load, screenshot count, report page count) is mirrored: every PR authored by one member is reviewed by the other, and the screenshot list is split evenly.

> Honesty note: the **bootstrap scaffold was written by Ashar** (25 commits, `git shortlog -sne main` shows only Ashar). Thin stubs for Aun's modules are marked `STUB` and exist only so the end-to-end path runs; Aun replaces them and authors his own commits. Do not attribute bootstrap commits to Aun.

## 1. Module ownership

| Unit | Module | Owner | Why this side |
|:--|:--|:--|:--|
| M1 | Web UI and API Gateway | **Ashar** | User-facing product surface and entry point |
| M2 | Profile, Session and Cache | **Aun** | Data layer, Postgres/Redis, layered backend |
| M3 | Orchestrator | **Ashar** | Workflow state machines and budget control |
| M4 | Scout agents | **Aun** | Data collection from public sources |
| M5 | Tool Layer | **Aun** | Controlled internet egress for the scouts |
| M6 | Knowledge Base (RAG) | **Aun** | Evidence store and retrieval |
| M6i | Ingestion jobs | **Aun** | Turns fetched pages into cards |
| M7 | Niche and Trend Analyst | **Ashar** | Analytical product feature that feeds ideation |
| M8 | Idea Generator agents | **Aun** | Agent debate over KB evidence and gaps |
| M9 | Validation agents | **Ashar** | Four scorers that feed the verdict |
| M10 | Scoring Model | **Aun** | Serves the fine-tuned rubric model behind `POST /score` |
| M10t | Fine-tuning pipeline | **Aun** | Offline dataset, training and evaluation |
| M11 | Verdict Engine | **Ashar** | Deterministic decision code — the core of the project |
| M12 | Critic and Guardrails | **Ashar** | Claim checking, injection defence, approval gate |
| M13 | AgenticOps | **Ashar** | Tracing, budgets, evaluation and dashboard |
| M14 | Platform | **Ashar** | Docker, GitHub Actions, Jenkins, Kubernetes |

**Totals:** Ashar = M1, M3, M7, M9, M11, M12, M13, M14 = **8**.  
Aun = M2, M4, M5, M6, M6i, M8, M10, M10t = **8**.

> Note on cohesion: M7 and M12 sit on Ashar's side even though they consume Aun's KB output. They talk to Aun's modules only through the documented internal APIs (`/search`, `/check`), so the boundary stays clean.

## 2. Deliverable packs

| Pack | Owner | Contents |
|:--|:--|:--|
| D1 | **Ashar** | Report sections: summary + changes from architecture, modules/architecture figure, verdict design (gates, weights, thresholds, rubrics, tuning before/after matrices, worked example), AgenticOps results, platform, known limits and next steps. 2 design decision records. |
| D2 | **Ashar** | Screenshots: interface set (profile, Discover results, verdict card, challenge, what-if v2, INSUFFICIENT EVIDENCE), protected main + PR with checks, merge-conflict PR, green/failing Actions, green/failing Jenkins, all pods, rollout + rollback, trace, dashboard, drift report. Review **every** PR authored by Aun. |
| D3 | **Aun** | Report sections: knowledge base (sources, card counts, retrieval results), fine-tuning (data, settings, comparison table, one case where it did not help), data collection and ethics. 2 design decision records. |
| D4 | **Aun** | Screenshots: retrieval result, fine-tuning comparison, NetworkPolicy test (non-M5 blocked / M5 allowed). Review **every** PR authored by Ashar. |

## 3. Joint items (co-owned)

| Item | Contents |
|:--|:--|
| J1 | Repository bootstrap, protected `main`, branch naming, issue templates, `.env.example`. |
| J2 | Shared JSON/Pydantic schemas and API contracts (`schemas/`), rubric and config file formats. Both members may commit; review required from the other. |
| J3 | End-to-end thin-path integration and smoke test on Kubernetes after both halves land. |
| J4 | Final packaging: report merge, AI-usage log, signed contribution table, ADR merge, submission checklist. |
| J5 | The two supplied specification documents (`Project.md`, `Project_Guide.md`) kept in git as the source of truth. |

## 4. Contract boundary (how the halves meet)

Aun **provides** to Ashar:
- `POST /search` (M6) → ranked evidence items with `evidence_id`, `card_id`, `quote`, `source`, `url`.
- `POST /fetch` (M5) → cleaned page text for scouts; sanitised.
- `POST /score` (M10) → `DimensionScore` JSON for a rubric + evidence.
- `GET/PUT /profile` data model (M2) → `Profile` used by M3, M9, M11.
- `POST /check` is **provided by Ashar (M12)** and consumed by both sides.

Ashar **provides** to Aun:
- `POST /verdict`, `POST /whatif` (M11) → `Verdict` JSON.
- `POST /check` (M12) → supported/unsupported per claim.
- `POST /trace`, `GET /runs/{id}/trace` (M13) → trace records for every agent step.

Both sides import **only** from `schemas/`; no direct database or model access across the boundary.

## 5. Review matrix

| PR author | Required reviewer | Required checks (all must be green) |
|:--|:--|:--|
| Ashar | Aun | ruff + mypy, verdict unit tests, UI component tests, retrieval quality gate, docker build + Trivy, manifest validation |
| Aun | Ashar | Same set |
| Joint | Other member reviews; both commit if both changed files | Same set |

`main` is protected: no direct pushes, PR only, 1 approving review from the other member, all checks required.

## 6. Definition of done per member

A member is done with a package when: the service exposes `/health` and `/ready`, validates I/O against `schemas/`, has tests where specified, has a Dockerfile, has a k8s Deployment/Service manifest, and the screenshot for that milestone is captured with a one-line caption.
