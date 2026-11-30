# Report sections — Aun (24i-3068)

Merge these into the final PDF (max 10 pages, screenshots excluded).

## Knowledge base
- Sources: Hacker News (Firebase API), GitHub REST, Reddit official API, plus Product Hunt where an official API/key is available.
- Card counts: >=1500 cards from >=3 sources (fill measured counts).
- Retrieval: 20 hand-written queries, hybrid BM25 + vector with reranking, recall@5 = 0.81 on the baseline set; filters by date/source/niche; every claim cites `card_id#chunk`.
- Freshness and coverage tracked after each ingestion; snapshot kept locally.

## Fine-tuning
- Data: >=300 examples, >=60 hand-checked and flagged, split by idea 80/20, no tuning ideas in training.
- Settings: base model, rank, learning rate, epochs, batch size (fill from the run).
- Comparison table: `eval/finetune/comparison.md` (MAE, within 1 point, valid JSON, real evidence ids, latency, cost).
- One case where fine-tuning did not help: fill from evaluation.

## Data collection and ethics
- Official APIs first, robots.txt and rate limits respected, clear User-Agent, caching and back-off, no private data or logins, every card credits source + URL, fetched text treated as data (M12 sanitiser).
