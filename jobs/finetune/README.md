# M10t — Fine-tuning pipeline (Aun)

Goal: a cheaper, faster, more consistent model that follows our rubric JSON and evidence rule — not a "smarter" model than the hosted one.

## Data
- >=300 (idea, evidence, dimension) examples from M6, covering all six dimensions and all score levels.
- Labels drafted with a hosted model; >=60 hand-checked and flagged `human_checked: true`.
- Split **by idea** 80/20. Ideas from `eval/labelled/` are never used for training.
- JSONL format: `{"messages": [{"role": "system"...}, {"role": "user"...}, {"role": "assistant"...}]}`.

## Train
Use a free Colab/Kaggle GPU, PEFT + TRL or Unsloth, LoRA/QLoRA on a 1B–3B model.

```
python jobs/finetune/build_dataset.py --kb-snapshot data/kb_snapshot.jsonl --out data/train.jsonl
python jobs/finetune/train.py --base Qwen/Qwen2.5-1.5B-Instruct --rank 16 --lr 2e-4 --epochs 3 --batch 4
python jobs/finetune/merge_and_export.py --adapter out/adapter --out out/merged
```

Record the actual settings here after the run: rank = ?, lr = ?, epochs = ?, batch = ?, base model = ?.

## Serve
Merge the adapter, optionally quantise (GGUF), serve behind M10 `POST /score`. Do not commit weights — use a release asset or registry. Set K8s requests/limits from `kubectl top`.

## Evaluate
`eval/finetune/comparison.md` must contain: MAE vs human scores, share within 1 point, valid-JSON rate, share of real evidence ids, latency and cost per score, for base / fine-tuned / hosted. Add one case where fine-tuning did not help and explain why.

If M10 output is invalid: retry once, then fall back to the hosted model and log the fallback.
