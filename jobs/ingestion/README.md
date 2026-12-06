# M6i — Ingestion jobs (Aun, 24i-3068)

Turn fetched or snapshot pages into deduplicated, chunked idea cards. Re-runnable without duplicates.

```bash
python -m jobs.ingestion.ingest --seed --snapshot data/kb_snapshot.jsonl --freshness-check
```

Pipeline (`jobs/ingestion/pipeline.py`):
1. Deduplicate by `card_id`, normalized `(source, url)`, and SHA-256 content hash.
2. Chunk each card into <=240-char evidence snippets while preserving `card_id#cN`.
3. Write `data/kb_snapshot.jsonl` and `data/freshness_report.json` with source/niche coverage and date span.

Measured on `data/kb_snapshot.jsonl`: **1,560 cards** across **4 sources** (`hackernews`, `github`, `reddit`, `producthunt`), **6,199 chunks**; second run adds **0** duplicates (`dropped_duplicates=1560`).
