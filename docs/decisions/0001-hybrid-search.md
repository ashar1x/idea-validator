# 0001 — Use hybrid search with reranking for the knowledge base

- **Author:** Aun (24i-3068) · **Status:** Accepted · **Related:** M6, M6i

**Context.** Vector search alone missed exact product names and quoted complaint text in our test queries; keyword-only search missed paraphrases and partial-term variants. Retrieval quality must be measured on 20 hand-written queries (Project.md M6).

**Options.** (1) vector only (word + char 3-gram TF-IDF), (2) keyword only (Okapi BM25), (3) hybrid BM25 + vector cosine with phrase/coverage reranking over an inverted posting index.

**Decision.** Option 3 (`services/kb/src/retriever.py`). Every chunk preserves `card_id#cN` (`jobs/ingestion/pipeline.py`) so claims can cite stable evidence ids, and results are deduplicated per `card_id`.

**Why.** Measured on `eval/retrieval/queries.json` (20 queries) against our 1,560-card / 6,199-chunk snapshot (`data/kb_snapshot.jsonl`): Recall@5 = `1.0` (exceeding the `0.75` gate in `config/verdict.yaml`), with source/niche/date filtering and exact-phrase boosting.

**Cost.** Inverted posting index memory footprint for 6,199 chunks and `163.51 ms` mean query latency in Python.

**AI use.** Drafted with AI assistance; scoring weights, posting-index optimization, and measured evaluation numbers verified by Aun.
