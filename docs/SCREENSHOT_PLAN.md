# Screenshot Plan — capture these at the named checkpoint

Source: Project.md Section 6 (Submission, item 3). Every screenshot needs a **one-line caption**. Save as `screenshots/<number>-<short-name>.png` and keep the caption in `screenshots/CAPTIONS.md`.

For "green/failing" pairs: capture the passing run first, then deliberately break one test, capture the failing run, and restore with a follow-up commit. Never leave a broken state merged.

**22 screenshots, 11 per member — exactly 50/50.**

## Ashar's 11 screenshots

| # | Screenshot | Capture right after | What must be visible |
|:--|:--|:--|:--|
| 01 | Protected main | J1 | Settings → Branches → `main` protected: require PR, required checks, 1 review |
| 02 | PR with required checks | J1 | PR #1 page, required checks green, one approving review |
| 03 | Merge-conflict PR | Phase 5 conflict | GitHub PR showing the conflict and resolution commits |
| 04 | Green GitHub Actions | A8 | All required PR checks green |
| 05 | Failing GitHub Actions | A8 (deliberate) | One named check failing; merge blocked |
| 06 | Green Jenkins | A9 | Build → Push → Deploy → Smoke all green |
| 07 | Failing Jenkins | A9 (deliberate) | Stage failing, "nothing promoted" |
| 08 | All pods running | A9 | `kubectl get pods -n idea-validator`, all Running/Ready |
| 09 | Rollout | A9 | `kubectl rollout status deploy/gateway` completing |
| 10 | Rollback | A9 | `kubectl rollout undo deploy/gateway` and status after |
| 11 | Dashboard | A7/J3 | Cost per verdict, latency, cache hit rate, fallbacks, approvals, blocked injections |

## Aun's 11 screenshots

| # | Screenshot | Capture right after | What must be visible |
|:--|:--|:--|:--|
| 12 | NetworkPolicy test | A9 | Non-M5 pod `curl` blocked; M5 pod `curl` succeeds |
| 13 | Interface — profile | A1 | Logged-in profile form (skills, hours, team, compute, goal) |
| 14 | Interface — Discover results | J3 | Ranked ideas, each with verdict and short reason |
| 15 | Interface — verdict card | A5 | Verdict, gates, six scores with evidence links, weights, confidence, stability |
| 16 | Interface — challenge | A5 | Skeptic objection, critic decision, score change |
| 17 | Interface — what-if version 2 | J3 | Applied change, new score, version 2 |
| 18 | Interface — INSUFFICIENT EVIDENCE | A5 | Card names the missing evidence, no guess |
| 19 | Trace | A7/J3 | One trace JSONL under a run id with tool/LLM steps |
| 20 | Drift report | A7/J3 | Freshness, niche coverage, verdict-distribution shift |
| 21 | Retrieval result | B4+B5 | 20-query gate result, ranked cards, evidence ids, filters |
| 22 | Fine-tuning comparison | B8 | Base / fine-tuned / hosted table and the failure case |

## Caption template

`1. Protected main — branch protection requires a PR, all checks and one review before merge.`

## Timing rule

I will print **`SCREENSHOT CHECKPOINT: …`** in chat when each milestone lands. Capture then, not before — the state may still change.
