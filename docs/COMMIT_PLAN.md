# Commit and PR Plan (git history must match `contribution-table.md`)

Branch naming: `ashar/<topic>` or `aun/<topic>`; joint work on `joint/<topic>`. `main` is protected: PR only, required reviewer = the *other* member, all checks green. Use conventional commits exactly as listed.

> History note (2026-11-30): the initial scaffold was written by Ashar and is the only history in the repo so far. `git shortlog -sne main` shows 25 commits, all Ashar. The J-series below is therefore marked `bootstrap — Ashar`. **Aun must author every B-series commit himself**; nobody fabricates his authorship.

Commit counts: **Ashar 12**, **Aun 12**, **joint 4** → equal. Every PR gets exactly one review from the other member.

## Phase 0 — Bootstrap (joint)

| # | Commit message | Author | Branch / PR |
|:--|:--|:--|:--|
| J1 | `chore(repo): initialise repository and protect main` | Ashar (bootstrap) | pushed to `main` before protection |
| J2 | `feat(schemas): add shared models and API contracts` | Ashar (bootstrap) | pushed to `main` before protection |

Screenshot checkpoint after J1: **protected main** and **PR #1 with required checks visible** (owner: Ashar).

## Phase 1 — Data and product skeletons

| # | Commit message | Author | Branch / PR |
|:--|:--|:--|:--|
| A1 | `feat(gateway): scaffold UI and API gateway with auth` | Ashar | `ashar/gateway` → PR #3 |
| B1 | `feat(profile): add layered Postgres/Redis backend and migrations` | Aun | `aun/profile` → PR #4 |
| A2 | `feat(orchestrator): add discover and validate state machines` | Ashar | `ashar/orchestrator` → PR #5 |
| B2 | `feat(scouts): add HN, GitHub and Reddit scouts with scheduling` | Aun | `aun/scouts` → PR #6 |
| B3 | `feat(tools): add controlled internet egress with sanitisation` | Aun | `aun/tools` → PR #7 |

Screenshot checkpoint after A1: **interface — profile screen** (owner: Ashar).

## Phase 2 — Knowledge and analysis

| # | Commit message | Author | Branch / PR |
|:--|:--|:--|:--|
| B4 | `feat(kb): add hybrid RAG search with evidence ids` | Aun | `aun/kb` → PR #8 |
| B5 | `feat(ingestion): add repeatable card ingestion pipeline` | Aun | `aun/ingestion` → PR #9 |
| A3 | `feat(analyst): add niche clustering and trend/gap detection` | Ashar | `ashar/analyst` → PR #10 |
| B6 | `feat(ideation): add ideator, gap analyst and skeptic debate` | Aun | `aun/ideation` → PR #11 |

Screenshot checkpoint after B4+B5: **retrieval result** (owner: Aun).

## Phase 3 — Decision core

| # | Commit message | Author | Branch / PR |
|:--|:--|:--|:--|
| A4 | `feat(validators): add four parallel evidence-bound scorers` | Ashar | `ashar/validators` → PR #12 |
| B7 | `feat(scorer): add model server with validation and fallback` | Aun | `aun/scorer` → PR #13 |
| B8 | `feat(finetune): add dataset, LoRA training and comparison` | Aun | `aun/finetune` → PR #14 |
| A5 | `feat(verdict): add deterministic gates, score and sensitivity` | Ashar | `ashar/verdict` → PR #15 |
| A6 | `feat(critic): add claim checks, injection defence and approvals` | Ashar | `ashar/critic` → PR #16 |

Screenshot checkpoint after A5: **verdict card**, **challenge**, **INSUFFICIENT EVIDENCE** (owner: Ashar).  
Screenshot checkpoint after B8: **fine-tuning comparison** (owner: Aun).

## Phase 4 — Ops and platform

| # | Commit message | Author | Branch / PR |
|:--|:--|:--|:--|
| A7 | `feat(agentops): add tracing, budgets, eval, drift and dashboard` | Ashar | `ashar/agentops` → PR #17 |
| A8 | `build(platform): add Dockerfiles, compose and PR checks` | Ashar | `ashar/platform-ci` → PR #18 |
| A9 | `build(platform): add Jenkinsfile, k8s, NetworkPolicy and HPA` | Ashar | `ashar/platform deployment` → PR #19 |
| B9 | `test(retrieval): add 20-query gate and baseline` | Aun | `aun/retrieval-eval` → PR #20 |

**Intentional merge conflict (required by Section 6):** before merging PR #19, create `ashar/verdict-tune` and `aun/retrieval-baseline` that edit the *same lines* in `config/verdict.yaml` (Ashar changes `T_go`, Aun changes the retrieval baseline block). Merge both branches; resolve the conflict in the PR. Screenshot: **merge-conflict PR** (owner: Ashar).

Screenshot checkpoints after A8: **green GitHub Actions** and deliberately **failing GitHub Actions** (owner: Ashar).  
After A9: **all pods running**, **rollout**, **rollback**, **NetworkPolicy test** (owners: Ashar for pods/rollout/rollback, Aun for NetworkPolicy).  
After Jenkins is wired: **green Jenkins** and deliberately **failing Jenkins** (owner: Ashar).

## Phase 5 — Integration and submission

| # | Commit message | Author | Branch / PR |
|:--|:--|:--|:--|
| J3 | `chore(integration): wire thin end-to-end path and smoke test` | Ashar | `ashar/thin-slice` → PR #21 |
| A10 | `docs(report): add verdict design, AgenticOps, platform and limits` | Ashar | `ashar/report` → PR #22 |
| B10 | `docs(report): add knowledge base, fine-tuning and ethics sections` | Aun | `aun/report` → PR #23 |
| J4 | `docs(submission): merge report, AI log, contribution table and ADRs` | both, each authoring their own edits | `joint/submission` → PR #24 |
| J5 | `docs(spec): add project description and setup guide` | Ashar (bootstrap) | pushed with the scaffold |

Screenshot checkpoints after J3: **Discover results**, **what-if version 2**, **trace**, **dashboard**, **drift report** (owner: Ashar).

## Review log to keep for the contribution table

| Member | PRs authored | PRs reviewed |
|:--|:--|:--|
| Ashar | #3, #5, #10, #12, #15, #16, #17, #18, #19, #22 | #4, #6, #7, #8, #9, #11, #13, #14, #20, #23 |
| Aun | #4, #6, #7, #8, #9, #11, #13, #14, #20, #23 | #3, #5, #10, #12, #15, #16, #17, #18, #19, #22 |
| Joint | #1, #2, #21, #24 | reviewed by the other member |

Counts are mirrored: **10 authored + 10 reviewed + 2 joint each**.
