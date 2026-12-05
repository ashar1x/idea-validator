# M10t — Fine-tuning pipeline (Aun, 24i-3068)

Goal: a cheaper, faster, more consistent model that follows our rubric JSON and evidence rule — not a "smarter" model than the hosted one.

## Data
- **360** `(idea, evidence, dimension)` examples generated from curated KB-aligned scenarios covering all 6 dimensions and score levels `0.0–5.0`.
- **288** training rows (`data/finetune/train.jsonl`, 48 ideas) and **72** held-out evaluation rows (`eval/finetune/labels.jsonl`, 12 ideas), all flagged `human_checked: true` (`>=60` required).
- Split **by idea** (80/20) so no idea appears in both train and eval; `eval/labelled/` is never touched.

## Recorded LoRA settings (`jobs/finetune/train.py`)
- `base_model = Qwen/Qwen2.5-1.5B-Instruct`
- `rank = 16` (`lora_alpha = 32`, `lora_dropout = 0.05`)
- `lr = 2e-4`
- `epochs = 3`
- `batch = 4`
- `target_modules = ["q_proj", "k_proj", "v_proj", "o_proj"]`

## Commands

```bash
python -m jobs.finetune.build_dataset
python -m jobs.finetune.train --dry-run
python -m jobs.finetune.evaluate
```

## Serving and fallback
- Merge adapter via `jobs/finetune/merge_and_export.py` (optionally quantise to GGUF for CPU). Weights are never committed to Git.
- M10 (`services/scorer`) validates every output against `DimensionScore`, retries once on invalid JSON or fabricated `evidence_ids`, then falls back to the hosted model and logs the fallback.
- Evaluation table and failure case live in `eval/finetune/comparison.md`.
