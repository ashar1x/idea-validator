# Handoff — Aun (24i-3068)

This is your half of the project. It is **exactly 50%** of the work: 8 module units (M2, M4, M5, M6, M6i, M8, M10, M10t) + deliverable packs D3 and D4 + equal share of joint items J1–J4. Ashar owns the other 8 modules (M1, M3, M7, M9, M11, M12, M13, M14) and packs D1/D2. See `docs/WORK_SPLIT.md` for the authoritative table.

## Start here

```powershell
git clone https://github.com/ashar1x/idea-validator.git
cd idea-validator
git checkout main && git pull
python -m venv .venv; . .venv/Scripts/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q                     # 62 tests, expected green
python scripts/thin_slice_check.py      # end-to-end slice, expected PASS
git checkout -b aun/kb-hybrid-search
```

If you cloned or fetched before 2026-12-03, the history was rewritten to fix
placeholder author identities. Discard the old local `main` and resync:

```powershell
git fetch origin
git reset --hard origin/main
```

The slice currently runs with a **STUB M6** at `services/kb` reading
`services/kb/fixtures/evidence.json` (synthetic, `fixture: true`). Your first task
replaces that stub. Keep the contract exactly: `POST /search` takes
`SearchRequest` and returns `SearchResponse` with `EvidenceItem` entries whose
`evidence_id` is `card_id#chunk`. The evaluator's evidence rule drops any id that
was not returned by `/search`, so stable ids are not optional.

## Ground rules

1. Work only on branches named `aun/<topic>` (e.g. `aun/kb-hybrid-search`). Never push to `main`.
2. Every commit is conventional: `feat(kb): ...`, `fix(ingestion): ...`, `test(retrieval): ...`. Use the exact messages in `docs/COMMIT_PLAN.md` so the git history matches the contribution table.
3. Open a PR for every branch. Ashar is the required reviewer. All required checks in `.github/workflows/pr-checks.yml` must be green.
4. You review every PR authored by Ashar. Approve only after running the checks locally.
5. Import shared types **only** from `schemas/`. Never reach into Ashar's services' databases or internals.
6. Every service exposes `GET /health` (process alive) and `GET /ready` (dependency reachable). No secrets in git; copy `.env.example` to `.env` locally.

## Stack and layout

Python 3.12 + FastAPI + Pydantic v2, pytest, ruff, mypy. One directory per module under `services/`, one Dockerfile per module, manifests in `k8s/`.

```
services/profile/    M2   routes -> services -> repositories (layered, as in Assignment 1)
services/scouts/     M4   Hacker News (Firebase API), GitHub REST, Reddit official API
services/tools/      M5   single internet exit; allow-list, rate limit, robots.txt, cache, sanitiser
services/kb/         M6   hybrid search + rerank, filters, card ids, freshness/coverage
services/ideation/   M8   Ideator, Gap Analyst, Skeptic debate (max 3 rounds)
services/scorer/     M10  POST /score, schema validation, retry once, hosted fallback
jobs/ingestion/      M6i  dedupe, chunk, embed, index; repeatable; >=1500 cards, >=3 sources
jobs/finetune/       M10t >=300 examples, >=60 hand-checked, LoRA/QLoRA, eval + comparison
eval/retrieval/      20 hand-written queries + baseline for the quality gate
```

## Your modules, in the order to build them

### B1 — M2 Profile, Session and Cache
- Postgres tables from Guide Figure 1: `users`, `profiles`, `ideas`, `idea_versions`, `verdicts`, `dimension_scores`, `approvals`, `traces_index`, `conversations`, plus `cards`, `card_sources`, `niches`, `niche_stats`, `ingestion_runs`.
- Redis for verdict and retrieval caches. **Cache keys must include profile id and rubric version** (e.g. `verdict:{profile_id}:{rubric_version}:{idea_hash}`). Expose cache hits in the response/trace.
- Layered backend: `routes/`, `services/`, `repositories/`. Alembic migrations.
- Endpoint: `GET, PUT /profile`, `/health`, `/ready`.
- Done when: migration runs from scratch, profile survives restart, cache hit visible.

### B2 — M4 Scout agents
- At least 3 official sources. Scheduled (K8s CronJob) and on-demand. Per-domain rate limits, back-off, failure handling, clear User-Agent.
- Scouts reach the internet **only** via M5 `POST /fetch` — never directly.
- Done when: a cron run adds cards from 3 sources and a source failure does not kill the run.

### B3 — M5 Tool Layer
- The single controlled exit to the internet. Domain allow-list, per-domain rate limit, robots.txt check, response cache, sanitiser that strips prompt-injection text (fetched text is data, never instructions).
- Endpoint `POST /fetch`, plus `/health`, `/ready`. Label pods `app=tool-layer` so the NetworkPolicy can allow only them egress.
- Done when: non-M5 pods cannot reach the internet (test with Ashar's k8s manifests), poisoned page text is stripped and logged.

### B4 — M6 Knowledge Base (RAG)
- Hybrid search (keyword + vector) with reranking; filters by date, source, niche; stable `card_id#chunk` ids for citations; freshness and coverage tracking.
- Endpoint `POST /search` returning ranked `EvidenceItem` objects (see `schemas/models.py`).
- Done when: 20 hand-written queries pass the baseline recall gate (`eval/retrieval/queries.json`).

### B5 — M6i Ingestion jobs
- Repeatable without duplicates (dedupe by source URL + content hash). Chunk while keeping `card_id`. Embed and index. Keep a snapshot so the system does not depend on a website being up.
- Done when: re-running the job adds 0 duplicates; >=1500 cards from >=3 sources; `ingestion_runs` records added/dropped.

### B6 — M8 Idea Generator agents
- Ideator, Gap Analyst and Skeptic. Max 3 debate rounds. Every idea cites gap evidence ids from M6. Ideas defeated with evidence are dropped.
- Consumes M7 gaps (Ashar provides via internal API) and the student profile (M2).
- Done when: every proposed idea has at least one evidence id and the trace shows the debate rounds.

### B7 — M10 Scoring Model
- Serves `POST /score`: input = rubric version + idea + evidence; output = `DimensionScore` validated against `schemas/models.py`.
- Model in its own container. If output is invalid, retry once, then fall back to a hosted model and log the fallback.
- Done when: invalid JSON triggers exactly one retry then a logged fallback; `/health`, `/ready` work.

### B8 — M10t Fine-tuning pipeline
- Build >=300 (idea, evidence, dimension) examples from the KB across all six dimensions and all score levels. Label with a hosted model, then **hand-check at least 60** and mark them. Split **by idea**, 80/20. Never use ideas from the labelled tuning set.
- LoRA/QLoRA on a 1B–3B model (free Colab/Kaggle GPU). Record rank, LR, epochs, batch size in `jobs/finetune/README.md`. Merge adapter, optionally quantise, serve behind M10. Do not commit weights.
- Evaluate base, fine-tuned and hosted models: MAE, share within 1 point, valid-JSON rate, real-evidence-id rate, latency, cost. Include one case where fine-tuning did **not** help.
- Done when: `eval/finetune/comparison.md` has the full table and the hand-checked flag count.

## Your deliverable packs

- **D3 — Report sections:** knowledge base (sources, card counts, retrieval results), fine-tuning (data, settings, comparison table, failure case), data collection and ethics. Add 2 design decision records in `docs/decisions/` (suggested: hybrid search; sanitising fetched text as data).
- **D4 — Screenshots:** retrieval result, fine-tuning comparison, NetworkPolicy test. One-line captions. Review all of Ashar's PRs.

## What you consume from Ashar (contracts only)

| Endpoint | Used by | Purpose |
|:--|:--|:--|
| `POST /verdict`, `POST /whatif` (M11) | M8 ideas get verdict cards | Deterministic verdict; never call the LLM for a verdict |
| `POST /check` (M12) | M8 / your guardrail tests | Claim supported or not; injection resistance |
| `POST /trace` (M13) | every agent step under your modules | Trace record with one `run_id` |

## What Ashar consumes from you

`POST /search` (M6), `POST /fetch` (M5), `POST /score` (M10), `GET/PUT /profile` data model (M2). Keep these stable; if you must change a field, update `schemas/models.py` in a joint PR and tell Ashar first.

## Screenshot moments for your work

Take these immediately after the named milestone (exact checklist in `docs/SCREENSHOT_PLAN.md`):

1. After B4/B5: **retrieval result** — query, ranked cards, ids and filters visible.
2. After B8: **fine-tuning comparison** — the base / fine-tuned / hosted table and the failure case.
3. After Ashar's A9 k8s commit: **NetworkPolicy test** — `curl` from a non-M5 pod fails, from M5 succeeds.

## Common mistakes to avoid (from Guide Section 12)

One giant prompt with no limits; caching a verdict without profile/rubric version in the key; a model deciding the verdict; scores or claims without evidence ids; competitor not in the KB; calling scouts or models directly from the browser; hard-coded `localhost` in an image; judging retrieval only by eye; losing the card id when chunking; renamed copies of existing products; leaving Docker/Jenkins/K8s to the last days.
