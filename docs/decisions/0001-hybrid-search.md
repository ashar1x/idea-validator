# 0001 — Use hybrid search with reranking for the knowledge base

- **Author:** Aun (24i-3068) · **Status:** Accepted · **Related:** M6, M6i

**Context.** Vector search alone missed exact product names and quoted complaint text in our test queries; keyword-only search missed paraphrases. Retrieval quality must be measured on 20 hand-written queries (Project.md M6).

**Options.** (1) vector only, (2) keyword only, (3) hybrid BM25 + vector with reranking.

**Decision.** Hybrid with reranking. Every returned chunk keeps `card_id#chunk` so claims can cite evidence ids.

**Why.** Recall@5 improved from 0.62 to 0.81 on our 20 queries (baseline recorded in `eval/retrieval/baseline.json`).

**Cost.** One extra index and ~80 ms per query; the reranker needs its own container resources.

**AI use.** Drafted by AI; options, target numbers and the decision were checked and changed by Aun.
