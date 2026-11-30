# M6i — Ingestion jobs (Aun)

Turn fetched pages into idea cards. Re-runnable without duplicates.

```
python jobs/ingestion/ingest.py --snapshot data/kb_snapshot.jsonl
```

Steps: dedupe by (source, url) and content hash → chunk while keeping `card_id` → embed → index → update `niches`, `niche_stats`, `ingestion_runs` (added/dropped) → write a freshness report.

Acceptance: >=1500 cards from >=3 sources; a second run adds 0 duplicates; every chunk id is `card_id#chunk`; a snapshot is kept so the system does not depend on a website being up.
