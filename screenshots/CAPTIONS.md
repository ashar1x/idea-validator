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
12. NetworkPolicy test — on Calico (`kind-idea-validator-netpol`), `deploy/scouts` internet egress is blocked (`Errno 101`), east-west to `tool-layer` succeeds (`200`), and `deploy/tool-layer` reaches the internet (`200`) (`12-networkpolicy.png`).
13. Profile — live Gateway UI profile and budget parameter panel (`13-profile.png`).
14. Discover results — live M7 niche trends and gaps feeding M8 Discover ideation (`14-discover.png`).
15. Verdict card — live Gateway UI showing `GO` (`75.0 / 100`), gates, six dimension scores with evidence links, weights, confidence, and stability (`15-verdict-card.png`).
16. Challenge — live M12 `/check` and M11 `/verdict` applying an evidence-backed competition objection (`16-challenge.png`).
17. What-if version 2 — live M11 `POST /whatif` proposing the smallest change to reach a stable `GO` (`17-whatif-v2.png`).
18. INSUFFICIENT EVIDENCE — live Gateway UI validating `idea_thin_evidence` and refusing to guess (`18-insufficient.png`).
19. Trace — append-only M13 JSONL trace recorded under one `run_id` from the live Gateway run (`19-trace.png`).
20. Drift report — M6i ingestion freshness and coverage report over 1,560 cards across 4 sources and 12 niches (`20-drift.png`).
21. Retrieval result — 20-query retrieval quality gate and measured `baseline.json` (`recall_at_5 = 1.0`) (`21-retrieval.png`).
22. Fine-tuning comparison — live evaluation of Base `Qwen2.5-1.5B-Instruct`, trained LoRA (`out/lora/adapter`), and Hosted Groq (`openai/gpt-oss-120b`) on 72 held-out rows plus `ft_idea_052` `risk` failure (`22-finetune.png`).
