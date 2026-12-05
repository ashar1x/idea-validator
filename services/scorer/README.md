# M10 — Scoring Model (Aun, 24i-3068)

Serves `POST /score` with versioned rubrics (`rubrics/*.yaml`), deterministic feature extraction, strict `DimensionScore` validation, **single retry** on invalid JSON or unretrieved `evidence_ids`, and **logged hosted-model fallback**.

Exposes `/health`, `/ready`, and `/metrics` (requests, retries, fallbacks, average latency).
