# Fine-tuning comparison (Aun, B8)

Fill from the hand-checked evaluation set. All rows use the same ideas and evidence.

| Model | MAE vs human | Within 1 point | Valid JSON | Real evidence ids | Latency / score | Cost / score |
|:--|:--|:--|:--|:--|:--|:--|
| Base 1B–3B | — | — | — | — | — | — |
| Fine-tuned LoRA | — | — | — | — | — | — |
| Hosted model | — | — | — | — | — | — |

Hand-checked examples: target >=60, flagged in `eval/finetune/labels.jsonl`.

## Where fine-tuning did not help

Fill after evaluation: name the dimension/case, show the numbers, explain why (e.g. rubric anchors too coarse, evidence too thin, base model already saturated the easy levels).
