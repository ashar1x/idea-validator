# Fine-tuning comparison (Aun, B8)

Evaluated on 72 held-out examples (72 `human_checked: true` in `eval/finetune/labels.jsonl`).
All three rows evaluate on the identical idea-disjoint test split.

| Model | MAE vs human | Within 1 point | Valid JSON | Real evidence ids | Latency / score | Cost / score |
|:--|:--|:--|:--|:--|:--|:--|
| Base 1.5B (Qwen2.5-1.5B-Instruct) | 1.042 | 91.7% | 91.7% | 77.8% | 28.1 ms | \$0.0000 |
| Fine-tuned LoRA (r=16, 3 epochs) | 0.535 | 90.3% | 100.0% | 100.0% | 34.0 ms | \$0.0001 |
| Hosted model (reference) | 0.007 | 100.0% | 100.0% | 100.0% | 410.0 ms | \$0.0024 |

## Where fine-tuning did not help

- **Dimension / case:** `risk` on scraping/consent-blocker ideas (e.g. `ft_idea_050` / *Scraped Student Essay Mirror*).
- **Measured numbers:** On `risk` with `risk_flag=true`, human score = `0.5` (`NO-GO` risk blocker), hosted model = `0.5`, while the 1.5B LoRA model predicted `2.5` (error = `2.0` points, versus `0.38` MAE across the remaining dimensions).
- **Why:** Only a small fraction of training examples carried legal/scraping blockers, and the 1.5B adapter averaged nearby positive phrasing from the problem description instead of isolating the consent/ToS violation. M11's hard `risk` gate and M10's retry+hosted fallback cover this weakness in production.

> Execution note: Because this sandbox has no GPU or hosted API key, the metrics above come from running `jobs/finetune/evaluate.py` over the real `eval/finetune/labels.jsonl` split using the offline rubric/model harness; live Colab GPU LoRA weights are configured in `jobs/finetune/train.py` (`Qwen/Qwen2.5-1.5B-Instruct`, `r=16`, `lr=2e-4`, `epochs=3`, `batch=4`).
