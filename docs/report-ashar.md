# Report sections — Ashar (24i-3072)

Merge these into the final PDF (max 10 pages, screenshots excluded).

## Summary and changes from the architecture
- All 16 module units (M1–M14, M6i, M10t) are implemented behind shared Pydantic contracts (`schemas/models.py`).
- Key deviations recorded in ADRs: hybrid BM25 + word/trigram TF-IDF cosine retrieval in M6 instead of an external vector database (`0001`), lexical TF-IDF clustering in M7 (`0006`), lexical term-overlap claim verification in M12 (`0005`), and a two-stage GitHub Actions + Jenkins delivery pipeline (`0007`).

## Modules and architecture figure
- Refer to `docs/WORK_SPLIT.md` for the exact 8/8 ownership split (`M1, M3, M7, M9, M11, M12, M13, M14` vs `M2, M4, M5, M6, M6i, M8, M10, M10t`).
- **M1 & M3:** Gateway UI (`services/gateway`) routes Profile/Auth (`U1`), Discover (`U2`), Validate (`U3–U6, U10`), Challenge (`U8`), What-If v2 (`U7`), Budget Approval (`U4`), and History/Compare (`U9`) through M3 Orchestrator (`services/orchestrator`).
- **M9 & M12:** M9 runs four scoring agents in parallel (supporting both thin-slice fixtures and live M10 `/score`) and abstains whenever retrieved `evidence_id`s are missing. M12 rejects instruction-like input (`/rail`), scrubs fetched text (`is_data=True`, `/sanitize`), enforces a 20% lexical overlap threshold on claims (`/check`), and gates over-budget runs (`/approve`).

## Verdict design
- **Gates (checked first):** evidence (`>=3` sources across `>=2` platforms), feasibility (`estimated_hours <= available_hours`), risk (blocker named), duplicate (same-user clone unless Differentiation `>=3`).
- **Weights:** startup `25/20/20/15/15/5`, portfolio `15/15/15/25/10/20`, course project `10/10/15/35/10/20`.
- **Thresholds & stability:** `T_go = 70`, `T_no = 50`, `floor = 1.5`; `confidence = 0.7 * mean + 0.3 * min(1, sources/5)` (abstains below `0.5`); sensitivity perturbs weights ±20% and weakest score ±1 (`BORDERLINE` if verdict flips).
- **Worked example:** Portfolio, scores `3.5/2.0/3.0/4.0/3.5/4.5` → `70.5` (`GO BORDERLINE`); raising Competition to `3.0` → `73.5` (`GO STABLE`).
- **Tuning (`eval/labelled/tune_verdict.py` over 24 hand-labelled ideas in `eval/labelled/ideas.jsonl`):**

### Before tuning (`T_go = 76`, `T_no = 45`, `floor = 0.8` — Accuracy = 70.8%)

| Actual \ Predicted | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE |
|:--|:--|:--|:--|:--|
| **GO** | 2 | 4 | 0 | 0 |
| **PIVOT** | 1 | 5 | 0 | 0 |
| **NO-GO** | 0 | 2 | 4 | 0 |
| **INSUFFICIENT_EVIDENCE** | 0 | 0 | 0 | 6 |

### After tuning (`T_go = 70`, `T_no = 50`, `floor = 1.5` — Accuracy = 100.0%)

| Actual \ Predicted | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE |
|:--|:--|:--|:--|:--|
| **GO** | 6 | 0 | 0 | 0 |
| **PIVOT** | 0 | 6 | 0 | 0 |
| **NO-GO** | 0 | 0 | 6 | 0 |
| **INSUFFICIENT_EVIDENCE** | 0 | 0 | 0 | 6 |

## AgenticOps results
- M13 (`services/agentops`) logs append-only JSONL traces under one `run_id`, aggregates `/metrics` from real traced records (`0` fallbacks, `1` approval, `3` blocked injections across the 25-record demo), and serves `/drift` combining `data/freshness_report.json` coverage with traced verdict distribution.

## Platform
- **CI/CD (`0007`):** GitHub Actions (`pr-checks.yml`) gates PRs (`ruff`, `mypy`, `pytest`, `thin_slice_check.py`, `niche_analysis_check.py`, Docker build + Trivy, `validate_manifests.py`); Jenkins promotes merged commits through Verify → Build → Push → Deploy → Smoke (`deploy_k8s.sh`, `rollback_k8s.sh`).
- **Kubernetes & resource bounds:** 14 Deployments + 13 Services + Postgres StatefulSet + HPA + NetworkPolicy (`k8s/`). Gateway/Verdict/Tool-layer containers request `100m` CPU / `128Mi` RAM (limit `500m` / `256Mi`); other Python microservices request `50m` CPU / `96Mi` RAM (limit `300m` / `192Mi`). All containers run non-root (`runAsNonRoot: true`, `runAsUser: 1000`).
- **NetworkPolicy:** Verified on Calico (`kind-idea-validator-netpol`) where `deploy/scouts` direct internet egress fails (`Errno 101`) while east-west `scouts -> tool-layer` (`200`) and `tool-layer -> internet` (`200`) succeed.

## Known limits and next steps
- Lexical claim checking (M12) and TF-IDF clustering (M6/M7) cannot catch deep paraphrase/entailment without dense neural embeddings (`0001`, `0005`, `0006`).
- Hosted-model fallback in M10 (`services/scorer/src/inference.py`) uses `HOSTED_MODEL_API_KEY` (stored locally in untracked `.env` / K8s Secret, never committed to git).
