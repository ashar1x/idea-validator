# Screenshots — where to save and what to label

Save every image in **this folder**, using the exact filenames below. PNG is preferred. Each file already has its one-line caption in `screenshots/CAPTIONS.md`; keep them in sync.

Naming rule: `NN-short-name.png` (two digits, lowercase, hyphens). Do not rename after capturing.

## Ashar — save under `screenshots/ashar/`

| File | Checkpoint | Exactly what to capture |
|:--|:--|:--|
| `01-protected-main.png` | after branch protection | Settings → Branches → `main` rule: require PR, 1 approval, status checks, no force push |
| `02-pr-checks.png` | throwaway PR | PR page with all required checks green + 1 approving review |
| `03-merge-conflict.png` | conflict PR | PR showing the conflict and the resolution commits |
| `04-actions-green.png` | CI passing | Actions run, all jobs green |
| `05-actions-failing.png` | deliberately broken test | Actions run, one job red, merge blocked |
| `06-jenkins-green.png` | Jenkins success | Stages Build → Push → Deploy → Smoke green |
| `07-jenkins-failing.png` | deliberately broken stage | Pipeline red, "nothing promoted" |
| `08-pods-running.png` | after `kubectl apply -f k8s/` | `kubectl get pods -n idea-validator` all Running/Ready |
| `09-rollout.png` | after image update | `kubectl rollout status deploy/gateway -n idea-validator` |
| `10-rollback.png` | after bad release | `kubectl rollout undo deploy/gateway -n idea-validator` + status |
| `11-dashboard.png` | after a run | dashboard: cost/verdict, latency, cache hits, fallbacks, approvals, blocked injections |

## Aun — save under `screenshots/aun/`

| File | Checkpoint | Exactly what to capture |
|:--|:--|:--|
| `12-networkpolicy.png` | after NetworkPolicy applied | non-M5 `curl` blocked, M5 `curl` succeeds |
| `13-profile.png` | UI profile page | saved profile fields |
| `14-discover.png` | Discover run | ranked ideas + verdict + short reason |
| `15-verdict-card.png` | Validate run | gates, six scores with evidence links, weights, confidence, stability |
| `16-challenge.png` | Challenge button | objection, critic decision, score change |
| `17-whatif-v2.png` | What-if applied | new score and version 2 |
| `18-insufficient.png` | thin-evidence idea | card names missing evidence, no guess |
| `19-trace.png` | after a run | trace JSONL under one `run_id` |
| `20-drift.png` | after ingestion | freshness, niche coverage, verdict shift |
| `21-retrieval.png` | retrieval eval | 20-query result, ranked cards, evidence ids |
| `22-finetune.png` | after fine-tuning | base/fine-tuned/hosted table + failure case |

## Folders

`ashar/` and `aun/` already exist. If a screenshot is taken by the other member by mistake, move the file rather than re-capturing.
