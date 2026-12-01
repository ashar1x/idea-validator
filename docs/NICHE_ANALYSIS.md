# M7 — Niche and Trend Analyst

Status: **implemented and proven locally on 2026-12-01** by
`python scripts/niche_analysis_check.py`. The demo route uses **FIXTURE cards**;
the real route analyses caller-supplied cards from M6/M6i.

## What is real vs fixture

| Piece | Real now? | Honest description |
|:--|:--|:--|
| Clustering | Yes | TF-IDF cosine similarity and union-find, deterministic. |
| Monthly series | Yes | Counts by `published_at` (or `fetched_at`), missing months filled with 0. |
| Trend label | Yes | Least-squares slope with explicit thresholds in `config/analyst.yaml`. |
| Gap rule | Yes | Repeated problem plus a solution-overlap check; evidence ids are card ids. |
| Demo cards | **No — FIXTURE** | 23 synthetic cards in `services/analyst/fixtures/cards.json`, labelled in the file and in every response. |
| Real ingestion | **No** | Aun's M6i supplies cards later through `POST /analyze`. |

## API

```
GET  /niches                     fixture demo, response has fixture=true
POST /analyze                    caller-supplied cards, response has fixture=false
GET  /niches/{niche_id}/gaps     gaps for one fixture niche (404 if unknown)
```

`NicheAnalysisResponse` contains `niches`, `gaps`, `fixture`, `note` and
`config_version`. A `NicheSummary` carries `niche_id`, `name`, `card_ids`,
`keywords`, `sources`, `total_cards`, `trend`, `slope_per_month` and
`monthly_counts`. A `NicheGap` carries `gap_id`, `niche_id`, `statement`,
`evidence_ids`, `demand_count`, `supply_count`, `opportunity` and `reason`.

## What the fixture run actually prints

```
GET /niches -> fixture=True niches=3 gaps=1
    Interview Prep: cards=10 trend=saturated slope=0.0 months=2026-07..2026-11
    Lecture Notes: cards=7 trend=rising slope=0.143 months=2026-06..2026-11
    Student Budgeting: cards=6 trend=flat slope=0.0 months=2026-01..2026-06
    gap gap_lecture-notes_01: demand=5 supply=0
        evidence=['card_ln_01', ..., 'card_ln_05']
```

The lecture gap exists because five cards state the same problem (searching
lecture recordings before an exam) while no card in that niche offers a matching
solution. The budgeting niche repeats a problem too, but its cards do solve it,
so no gap is reported. The interview niche is high-volume and not growing, so it
is `saturated`.

## How to defend it in the viva

**Why TF-IDF and not embeddings?** It is reproducible, has no model cost and
every decision can be shown. The report states the limit: a paraphrase with an
extra word is a different problem key. This is a deliberate first pass, not a
claim of semantic understanding.

**Why union-find?** Similarity is pairwise. Union-find turns the similarity graph
into clusters in one pass. Ordering the cards by id before the pass makes the
result byte-for-byte deterministic, and there is a test for that.

**Why fill missing months with zero?** Otherwise a quiet month disappears and a
trend line is drawn between the wrong dates. The series must be contiguous before
a slope means anything.

**Why can a high-volume niche be `saturated` but a growing one be `rising`?**
Growth is checked first. Ten cards that are flat show a crowded market; ten cards
that keep rising are still rising.

**How does this feed M8 and M9?** M8 reads the gap list and must cite
`evidence_ids`; M9 can use the niche keywords and totals as computed features.
Both talk to M7 only through the HTTP contract above.

## Rules

All thresholds are in `config/analyst.yaml`:

- `clustering.similarity_threshold` — cosine cut for two cards to join a niche.
- `trend.rising_slope_per_month` — growth needed for `rising`.
- `trend.saturated_total_cards` — volume needed for `saturated`.
- `gaps.min_demand_cards` — how often a problem must repeat.
- `gaps.solution_overlap` — how much solution text must match the problem.
- `gaps.max_supply_ratio` — how much supply is still allowed before it is not a gap.

## Run it

```powershell
python -m pytest services/analyst -q
python scripts/niche_analysis_check.py
```

## Screenshot checkpoint

None of the 22 graded screenshots is an M7 screen. M7 output feeds screenshot
**14 — Discover results** (Aun's interface work) and the niche-coverage part of
**20 — Drift report** (M13). Do not capture a dev image for this module.
