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
- **Settings (`jobs/finetune/train.py`):** Base model `Qwen/Qwen2.5-1.5B-Instruct`, LoRA `rank = 16`, `lora_alpha = 32`, `lora_dropout = 0.05`, `lr = 2e-4`, `epochs = 3` (`216` steps), `batch_size = 4`, target modules `["q_proj", "k_proj", "v_proj", "o_proj"]`, trained in `bf16` on an NVIDIA RTX 2000 Ada (`8 GB` VRAM) in `200.1 s` (`train_loss = 0.272`, `eval_loss = 0.04908`, `eval_mean_token_accuracy = 98.33%`).
- **Comparison (`eval/finetune/comparison.md`, live GPU & Groq inference over all 72 held-out rows in `eval/finetune/labels.jsonl`):**

| Model | MAE vs human | Within 1 point | Valid JSON | Real evidence ids | Latency / score | Cost / score |
|:--|:--|:--|:--|:--|:--|:--|
| Base 1.5B (`Qwen/Qwen2.5-1.5B-Instruct`) | 2.451 | 18.1% | 40.3% | 0.0% | 7,307.7 ms | \$0.0000 (local) |
| Fine-tuned LoRA (`r=16`, 3 epochs) | 0.597 | 87.5% | 100.0% | 100.0% | 13,628.3 ms | \$0.0000 (local) |
| Hosted model (Groq `openai/gpt-oss-120b`) | 1.076 | 68.1% | 100.0% | 75.0% | 1,318.8 ms | \$0.0003 |

- **One case where fine-tuning did not help:** On `risk` with legal/scraping blockers (`ft_idea_052` *Scraped Student Essay Mirror*), human score = `0.5` and hosted Groq (`openai/gpt-oss-120b`) = `0.0`, whereas the fine-tuned 1.5B LoRA adapter predicted `4.0` (error = `3.5` points; `risk` had the highest LoRA per-dimension MAE at `0.750` vs `0.333` on `competition`) because rare consent/ToS violations were overridden by the majority `4.0` training pattern. M11's hard `risk` gate and M10's retry+hosted fallback mitigate this.
- **Adapter export:** Merged adapter exported to `out/merged` via `jobs/finetune/merge_and_export.py` (gitignored; weights are never committed).

## Data collection and ethics

- Official APIs first: Hacker News Firebase API, GitHub REST API, Reddit official JSON API; no HTML scraping where an official API exists.
- M5 enforces domain allow-listing, private-IP blocking, `robots.txt` checks, clear `User-Agent`, per-domain rate limits, backoff, and caching.
- No logins or private user data collected; every `IdeaCard` and `EvidenceItem` retains its `source` and `url`.
- Fetched text is treated strictly as untrusted data (`is_data=True`), scrubbed of prompt-injection directives at M5 before reaching M6 or M9/M10.
- Local snapshot (`data/kb_snapshot.jsonl`) ensures reproducible offline runs without depending on live external websites.
