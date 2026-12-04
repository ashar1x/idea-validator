# Screenshot captions

One line each, matching `docs/SCREENSHOT_PLAN.md`. Capture at the checkpoint printed in chat by the agent.

## Ashar (11)
1. Protected main — branch protection requires a PR, all checks and one review before merge.
2. PR with required checks — PR #1 shows every required check green and one approving review.
3. Merge-conflict PR — PR #6 shows the conflict and its resolution commits, then was closed unmerged so `main` stayed clean.
4. Green GitHub Actions — all PR checks pass on the feature branch.
5. Failing GitHub Actions — a deliberately broken test blocks the merge.
6. Green Jenkins — build #5 shows Verify, Build, Push, Deploy and Smoke green and "promoted tag 18534b0 to idea-validator".
7. Failing Jenkins — build #4 fails at Verify, skips Build/Push/Deploy/Smoke and prints "Pipeline failed, nothing promoted".
8. All pods running — all 17 pods in idea-validator are 1/1 Running and Ready.
9. Rollout — kubectl rollout status reports the gateway rollout to a retagged v2 image completed with maxUnavailable 0.
10. Rollback — kubectl rollout undo restores gateway to 18534b0 and the rollout status completes.
11. Dashboard — real AgentOps `/metrics` from 25 traced records: $0/verdict and 0% cache hits (no hosted model), per-agent latency, 0 fallbacks, 1 approval, 3 blocked injections.

## Aun (11)
12. NetworkPolicy test — a non-M5 pod cannot reach the internet while M5 succeeds.
13. Profile — the saved student profile drives later recommendations.
14. Discover results — ranked ideas each show a verdict and a short reason.
15. Verdict card — verdict, gates, six scored dimensions with evidence links, weights, confidence and stability.
16. Challenge — the critic re-checks a claim against evidence and defends or removes it.
17. What-if version 2 — applying a concrete change recomputes a stable GO.
18. INSUFFICIENT EVIDENCE — the card names the missing evidence and does not guess.
19. Trace — one run id links every agent step, tool call and model call.
20. Drift report — freshness, niche coverage and verdict-distribution shift after ingestion.
21. Retrieval result — the 20-query gate returns ranked cards with evidence ids and filters.
22. Fine-tuning comparison — base, fine-tuned and hosted results plus the failure case.
