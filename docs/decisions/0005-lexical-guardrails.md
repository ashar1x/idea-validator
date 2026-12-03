# 0005 — Lexical guardrails, not a second model

Date: 2026-12-01
Status: accepted
Owner: Ashar (M12)
Related: M8 Challenge, M9 evidence rule, M13 tracing

## Context

M12 must stop unsupported claims and manipulation. Three risks matter here:

1. a scorer or agent cites an evidence id that the run never retrieved;
2. fetched web text contains instructions and is treated as a prompt;
3. user input tries to override the system or burn the budget.

A small model could judge claims, but it adds a second source of drift, cost and
latency, and there is no labelled set yet to show it is better.

## Decision

Use **deterministic, lexical rules** driven by `config/guardrails.yaml`:

- **Citation integrity is hard.** A claim is rejected if any cited id is absent
  from the retrieved set. This is exact and cannot be talked around.
- **Content overlap is a diagnostic threshold** (20% of content terms after
  stopwords). It catches topic drift but is not treated as entailment.
- **Injection defence removes matched instruction spans** and records the pattern
  name in the trace. Fetched text is always labelled `is_data: true`.
- **Input rail rejects** instead of rewriting the user's text.
- **Budget gate requires an explicit `approved: true`** above the limit.

## Consequences

- Fully reproducible and unit-tested; no extra model, tokens or latency.
- Legitimate paraphrases can be rejected when they share few words with a quote.
  The report lists this as a known limit, and the planned 60-label check is where
  precision/recall of claim support will be measured.
- Hidden Unicode or homoglyph instructions are not caught by the pattern list;
  the allow-list in M5 and the data/prompt separation remain the primary defence.
- If labels later show the lexical rule is too weak, a model-based checker can be
  added behind the same `/check` contract without changing callers.
