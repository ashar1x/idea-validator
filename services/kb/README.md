# M6 — Knowledge Base (RAG) (Aun, 24i-3068)

Hybrid retrieval over `data/kb_snapshot.jsonl` (>=1,560 idea cards across Hacker News,
GitHub, Reddit, and Product Hunt; >=6,199 chunks):

- **Lexical:** Okapi BM25 (`k1=1.5`, `b=0.75`) over card title, problem, summary, and chunk text.
- **Vector:** Sublinear word TF-IDF + character 3-gram cosine similarity via an inverted posting index.
- **Reranking:** Weighted blend (`0.50 * bm25 + 0.35 * vector + 0.15 * coverage + exact-phrase boost`), deduplicated by `card_id` while preserving `card_id#cN` citation ids.
- **Filters:** `source`, `niche`, `after`, `before`.
- **Thin-slice guard:** Returns fixture items with `fixture=True` for `idea_lecture_notes` and `idea_thin_evidence` unless `KB_FORCE_REAL=1`.

## Commands

```bash
python -m jobs.ingestion.ingest --seed --freshness-check
pytest services/kb jobs/tests/test_ingestion.py eval/retrieval -q
```
