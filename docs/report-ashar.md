# Report sections — Ashar (24i-3072)

Merge these into the final PDF (max 10 pages, screenshots excluded).

## Summary and changes from the architecture
- Thin end-to-end scaffold is running; list any deviations from Project.md Section 3 here.

## Modules and architecture figure
- Insert the system diagram; refer to `docs/WORK_SPLIT.md` for module ownership.
- M12: the input rail rejects instruction-like input; fetched text is scrubbed and marked as data; a claim must cite evidence retrieved in the same run; spending above the limit needs explicit approval. Rules live in `config/guardrails.yaml`. Limit: the claim check is lexical, not entailment (ADR 0005).

## Verdict design
- Gates: evidence (3 sources / 2 platforms), feasibility (estimate <= available hours), risk (blocker named), duplicate (same-user clone, Differentiation escape at 3).
- Weights: startup 25/20/20/15/15/5, portfolio 15/15/15/25/10/20, course project 10/10/15/35/10/20.
- Thresholds: T_go 70, T_no 50, floor 1.5; confidence = 0.7*mean + 0.3*min(1, sources/5), abstain below 0.5.
- Worked example: Portfolio, scores 3.5/2.0/3.0/4.0/3.5/4.5 -> 70.5, GO BORDERLINE; raising Competition to 3.0 -> 73.5, stable GO.
- Tuning: paste before/after confusion matrices from `eval/labelled/` here.

## AgenticOps results
- Tracing, budgets, prompt/rubric registry, evaluation harness, drift reports, dashboard metrics.

## Platform
- GitHub Actions required checks, Jenkins delivery, one image per module, K8s design, requests/limits measured with `kubectl top`.

## Known limits and next steps
- Fill after integration.
