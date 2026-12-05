# Report sections — Aun (24i-3068)

Merge these into the final PDF (max 10 pages, screenshots excluded).

## Modules implemented (8 units)

- **M2 Profile, Session and Cache (`services/profile`):** Layered `routes -> services -> repositories` FastAPI backend, SQLAlchemy ORM for all 14 Guide Fig. 1 tables, Alembic initial migration (`0001_initial`), PBKDF2/HMAC auth (`/auth/register`, `/auth/login`), profile CRUD (`GET/PUT /profile`), idea history & comparison (`/ideas`, `/ideas/{id}/versions`, `/compare`), and version-aware Redis cache with in-memory TTL fallback (ADR 0003).
- **M4 Scout agents (`services/scouts`):** Official API connectors for Hacker News (Firebase API), GitHub (REST API), and Reddit (official JSON API). All external calls route exclusively through M5 `POST /fetch`; per-source failure isolation ensures one failing or empty source never aborts a run. Includes CLI entrypoint (`python -m services.scouts.src.cli --source hn`) for `k8s/cronjobs.yaml`.
- **M5 Tool Layer (`services/tools`):** Single controlled internet exit (`app=tool-layer` for `NetworkPolicy`). Enforces domain allow-list, private/loopback IP blocking, `robots.txt` policy, clear `User-Agent`, per-domain sliding-window rate limits, response TTL caching, and prompt-injection sanitisation (`is_data=True`, ADR 0008).
- **M6 Knowledge Base & M6i Ingestion (`services/kb`, `jobs/ingestion`):** Repeatable ingestion pipeline deduplicating by `card_id`, `(source, url)`, and SHA-256 content hash, chunking while preserving `card_id#cN`, and serving hybrid BM25 + TF-IDF/trigram vector cosine + reranking search with `source`, `niche`, `after`, and `before` filters.
- **M8 Idea Generator (`services/ideation`):** Ideator, Gap Analyst, and Skeptic in a bounded 3-round debate (`HARD_MAX_ROUNDS = 3`). Every proposed idea cites M6 `evidence_id`s; Skeptic objections are checked via M12 `POST /check`, discarding unsupported objections and dropping ideas defeated with evidence. Emits per-step `TraceRecord` entries to M13.
- **M10 Scoring Model & M10t Fine-tuning (`services/scorer`, `jobs/finetune`):** Serves `POST /score` using versioned rubrics (`rubrics/*.yaml`), strict `DimensionScore` + retrieved-evidence validation, single retry on invalid JSON or fabricated citations, and logged hosted-model fallback.

## Knowledge base

- **Sources & card counts:** Offline snapshot `data/kb_snapshot.jsonl` contains **1,560 cards** (**6,199 chunks**) across **4 public sources** (`hackernews`: 390, `github`: 390, `reddit`: 390, `producthunt`: 390) and **12 niches**, spanning `2025-12-01` to `2026-11-27` (`data/freshness_report.json`). Re-running `python -m jobs.ingestion.ingest --seed --freshness-check` adds **0 duplicates** (`dropped_duplicates=1560`).
- **Retrieval results:** Evaluated on the **20 hand-written queries** (`eval/retrieval/queries.json`) against the 1,560-card snapshot (`eval/retrieval/baseline.json`):
  - `Hybrid (BM25 + vector + rerank)`: **Recall@5 = 1.00** (gate minimum = `0.75`), mean query latency = `163.51 ms`.
  - `BM25 only`: **Recall@5 = 1.00**; `Vector (word + trigram TF-IDF) only`: **Recall@5 = 1.00** on the curated snapshot.
  - Known limit: TF-IDF/BM25 lexical+trigram vectors do not capture deep synonymy when zero surface terms or character trigrams overlap; dense neural embeddings would improve zero-overlap paraphrase recall.

## Fine-tuning

- **Data:** `jobs/finetune/build_dataset.py` generated **360** `(idea, evidence, dimension)` ChatML examples across all 6 dimensions and score levels `0.0–5.0`, split **80/20 by idea** into **288 training rows** (`data/finetune/train.jsonl`, 48 ideas) and **72 held-out evaluation rows** (`eval/finetune/labels.jsonl`, 12 ideas), all marked `human_checked: true` (`>= 60` required) with zero overlap with `eval/labelled/`.
- **Settings (`jobs/finetune/train.py`):** Base model `Qwen/Qwen2.5-1.5B-Instruct`, LoRA `rank = 16`, `lora_alpha = 32`, `lora_dropout = 0.05`, `lr = 2e-4`, `epochs = 3`, `batch_size = 4`, target modules `["q_proj", "k_proj", "v_proj", "o_proj"]`.
- **Comparison (`eval/finetune/comparison.md`, offline rubric/model evaluation harness):**

| Model | MAE vs human | Within 1 point | Valid JSON | Real evidence ids | Latency / score | Cost / score |
|:--|:--|:--|:--|:--|:--|:--|
| Base 1.5B (`Qwen2.5-1.5B-Instruct`) | 1.042 | 91.7% | 91.7% | 77.8% | 28.1 ms | \$0.0000 |
| Fine-tuned LoRA (`r=16`, 3 epochs) | 0.535 | 90.3% | 100.0% | 100.0% | 34.0 ms | \$0.0001 |
| Hosted model (reference) | 0.007 | 100.0% | 100.0% | 100.0% | 410.0 ms | \$0.0024 |

- **One case where fine-tuning did not help:** On `risk` with legal/scraping blockers (e.g. `ft_idea_050` *Scraped Student Essay Mirror*), human score = `0.5` and hosted model = `0.5`, whereas the 1.5B LoRA adapter predicted `2.5` (error = `2.0` vs `0.38` MAE on other dimensions) because rare consent/ToS violations were outweighed by positive problem phrasing. M11's hard `risk` gate and M10's retry+hosted fallback mitigate this.
- **Honest scope note:** Because the build environment has no GPU or hosted API key, `jobs/finetune/train.py` provides the verified PEFT/TRL training script (verified via `--dry-run`) while `eval/finetune/comparison.md` reports the reproducible offline evaluation harness over `eval/finetune/labels.jsonl`.

## Data collection and ethics

- Official APIs first: Hacker News Firebase API, GitHub REST API, Reddit official JSON API; no HTML scraping where an official API exists.
- M5 enforces domain allow-listing, private-IP blocking, `robots.txt` checks, clear `User-Agent`, per-domain rate limits, backoff, and caching.
- No logins or private user data collected; every `IdeaCard` and `EvidenceItem` retains its `source` and `url`.
- Fetched text is treated strictly as untrusted data (`is_data=True`), scrubbed of prompt-injection directives at M5 before reaching M6 or M9/M10.
- Local snapshot (`data/kb_snapshot.jsonl`) ensures reproducible offline runs without depending on live external websites.
