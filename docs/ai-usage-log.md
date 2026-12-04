# AI usage log

Template from Guide Section 11.2. Fill one row per significant AI-assisted change. "What you changed" and "Why" must be written by the member, not the tool.

| Date | Tool | What you asked for | What you changed | Why | Member |
|:--|:--|:--|:--|:--|:--|
| 2026-11-30 | OpenCode agent | Read Project.md and Project_Guide.md, design an exact 50/50 split and produce handoff, commit and screenshot plans | Kept the module split at 8/8, reassigned M7 and M12 to the product half for cohesion, rewrote the screenshot split to 11/11 | Split had to be checked against git history; module and screenshot counts had to be exactly even | Ashar |
| 2026-11-30 | OpenCode agent | Draft shared Pydantic schemas and a deterministic verdict engine with unit tests | Added explicit gate ordering, version fields and sensitivity/what-if logic; tightened evidence requirements | Project.md Section 5 requires gates first and no LLM in the verdict | Ashar |
| 2026-11-30 | OpenCode agent | Audit the 25 bootstrap commits, rewrite any Aun-authored commits to Ashar, remove false co-author trailers, harden `.gitignore`, add screenshot folder + labels | [Ashar to complete] | [Ashar to complete] | Ashar |
| 2026-11-30 | OpenCode agent | Build the thin vertical slice (gateway → orchestrator → stub KB → four scorers → verdict → trace) and prove it end to end | [Ashar to complete] | [Ashar to complete] | Ashar |
| 2026-12-01 | OpenCode agent | Confirm Aun's approval on PR #1, capture the branch-protection and PR-checks screenshots, then open a separate screenshot PR | [Ashar to complete] | [Ashar to complete] | Ashar |
| 2026-12-01 | OpenCode agent | Turn M14 into a tested delivery pipeline: fix the empty Kubernetes images, add build/push/deploy/rollback scripts, enforce a manifest contract, and rewrite Jenkins and the smoke test | [Ashar to complete] | [Ashar to complete] | Ashar |
| 2026-12-01 | OpenCode agent | Implement M12 critic and guardrails and wire the input rail and injection defence into the Validate pipeline | [Ashar to complete] | [Ashar to complete] | Ashar |
| 2026-12-03 | OpenCode agent | Rewrite the nine placeholder-authored commits to Ashar, restore the M12 log entries a conflict merge dropped, rebuild PR #3 on clean history, and capture screenshots 03 to 05 | [Ashar to complete] | [Ashar to complete] | Ashar |
| 2026-12-04 | OpenCode agent | Stand up a Jenkins controller with Docker, Python and kubectl; parameterise the image registry prefix; fix executable bits and Windows CRLF in the delivery scripts; run a real green/failing Jenkins pair; capture screenshots 06 to 10 from the live Jenkins UI and real kubectl windows | [Ashar to complete] | [Ashar to complete] | Ashar |
| 2026-12-04 | OpenCode agent | Add a trace-backed AgentOps metrics endpoint and dashboard, a harness that records real critic guardrail decisions, and capture screenshot 11 from the live dashboard | [Ashar to complete] | [Ashar to complete] | Ashar |
| — | — | — | — | — | Aun |

## M7 analyst session (2026-12-01)

| Date | Tool | What you asked for | What you changed | Why | Member |
|:--|:--|:--|:--|:--|:--|
| 2026-12-01 | OpenCode agent | Implement M7 niche clustering, monthly trends and evidence-backed gaps with tests and a no-Docker end-to-end check | [Ashar to complete] | [Ashar to complete] | Ashar |

Review focus for Ashar (M7 session):
- Read `services/analyst/src/niches.py` and `docs/decisions/0006-lexical-niche-clustering.md`; explain why TF-IDF was chosen and what it cannot merge.
- Run `python -m pytest services/analyst -q`; confirm the gap test rejects a problem that already has a solution.
- Run `python scripts/niche_analysis_check.py`; confirm `fixture=True` on the demo route and `fixture=False` on `POST /analyze`.
- Check `config/analyst.yaml`; all thresholds are visible there, not buried in code.

### Review focus for Ashar (history audit session)
- Confirm `git shortlog -sne main` shows only Ashar and that `git log main --pretty=format:"%b"` contains no `Co-authored-by: Aun`.
- Review `.gitignore` additions: `.env`/`.env.*` (with `!.env.example`), `*.gguf`, `*.safetensors`, `*.pt`, model/weight folders.
- Review `screenshots/README.md` and confirm the 22 filenames match what you will actually capture.

### Review focus for Ashar (thin-slice session)
- Read `docs/THIN_SLICE.md` and be able to explain, in your own words, why the evidence gate fails to `INSUFFICIENT_EVIDENCE` and why gates override the weighted score.
- Run `python scripts/thin_slice_check.py`; check that both runs say `fixture=True` and that the second says `INSUFFICIENT_EVIDENCE`.
- `git log --oneline main..ashar/thin-slice` — 11 commits, all `Ashar <24i-3072@students.nuces.edu.pk>`.
- Confirm no `.env`, weights or traces are tracked: `git ls-files | Select-String -Pattern "\.env$|\.gguf$"`.

### Review focus for Ashar (screenshot session)
- Open `screenshots/ashar/01-protected-main.png` and confirm it is the live Settings → Branches rule, not a mock.
- Open `screenshots/ashar/02-pr-checks.png` and confirm PR #1 shows `o0on approved these changes` and `1 check passed` on the same page.
- Check the filenames against `screenshots/README.md`; do not rename after capture.

### Review focus for Ashar (platform session)
- Run `python jobs/validate_manifests.py`; confirm it reports 13 modules, 14 Deployments and 13 Services, then break one image tag in a scratch copy and watch it fail.
- Read `jobs/validate_manifests.py` and `docs/PLATFORM.md`; be able to say what the checker proves and what it cannot prove without Docker and a cluster.
- Read `Jenkinsfile`; explain why Actions gates the pull request and Jenkins only promotes the merged commit, and how `ROLLBACK=true` works.
- Run `pytest jobs -q`; confirm the mutation tests catch a missing probe, a root container and a wrong Service selector.
- Do not claim a green Jenkins, pods, rollout or rollback screenshot until those exist; the status table in `docs/PLATFORM.md` lists them as unverified.

### Review focus for Ashar (M12 critic session)
- Read `services/critic/src/guardrails.py` and `docs/decisions/0005-lexical-guardrails.md`; be able to say why the claim check is lexical and what it cannot catch.
- Run `python -m pytest services/critic -q`; the tests show a fabricated citation rejected and a poisoned quote scrubbed.
- Run `python scripts/thin_slice_check.py`; confirm `input_rail allowed=True` and `sanitize_evidence ... is_data=True` in the printed run.
- Check `config/guardrails.yaml` — the patterns and the 20% overlap threshold are the tunable rules, not hidden code.

### Review focus for Ashar (history rewrite session)
- Run `git shortlog -sne origin/main`; it must show only `Ashar <24i-3072@students.nuces.edu.pk>` plus genuine `o0on` merge commits, with no `SCD Project` and no `Ashar Ahmed`.
- Run `git diff backup/pre-rewrite-ca48754 origin/main --stat` locally; it must be empty — the rewrite changed author identities only, never content. `backup/pre-rewrite-ca48754` stays local and must never be pushed.
- Open PR #6: read the conflict banner, the resolution merge commit `b150aa9`, and the closing comment — it was closed without merging so `main` stayed clean.
- Confirm no deliberate-failure file exists on `main`; the screenshot 05 break lived on a throwaway branch and was reverted with a follow-up commit.


