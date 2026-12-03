# 0006 — Niche clustering on terms, not embeddings

Date: 2026-12-01
Status: accepted
Owner: Ashar (M7)
Related: M6/M6i cards, M8 ideation, M9 validation, M13 drift report

## Context

M7 must turn a stream of idea cards into named niches, a monthly time series per
niche, and a list of gaps that M8 and M9 can cite. The cards arrive from Aun's
ingestion pipeline later; during the M7 build there is no embedding service and
no labelled niche set to tune against.

Options:

1. call an embedding model and cluster vectors (semantic, but a second model,
   extra cost/latency and no way to defend the clusters yet);
2. hand-label niches (accurate for a demo, but not a repeatable module);
3. deterministic lexical clustering (reproducible, testable, no new dependency).

## Decision

Option 3.

- **Clustering:** unit-normalised TF-IDF over name, summary, problem, customer,
  text and niche tags; cosine similarity; union-find above
  `clustering.similarity_threshold`. Tags are repeated three times because they
  are strong, human-supplied signals.
- **Naming:** the majority `niche_tag` when it covers at least half the cluster;
  otherwise the top weighted terms. Ids are slugs, so M8 can address a niche.
- **Trend:** monthly card counts, gap-filled between the first and last month;
  least-squares slope. `rising` above +0.10 cards/month, `saturated` at 10+ cards
  with no such growth, otherwise `flat`.
- **Gap:** group problems that share the **same set of content terms** (word
  order and punctuation ignored). A group becomes a gap when at least two cards
  state it and at most half as many cards in the niche have solution text that
  overlaps it by 50%. Evidence ids are the exact card ids that stated the problem.

## Consequences

- Fully reproducible, unit-tested, no model, no token cost, no hidden step.
- Paraphrases that add or remove a content word become separate problem keys, so
  a real gap can be split or missed. This is the main known limit and is listed
  in the report.
- Tags can dominate a cluster when ingestion supplies them inconsistently.
- Generic words are only partly suppressed by IDF; the fixture is designed to
  expose this, and the tests pin the observed behaviour.
- If a labelled set later shows lexical clustering is too weak, an embedding
  pass can replace `_tfidf` behind the same `POST /analyze` contract. No caller
  changes.
