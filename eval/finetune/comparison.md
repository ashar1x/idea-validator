# Fine-tuning comparison (Aun, B8)

Evaluated via live inference on all **72** held-out examples (`72` `human_checked: true` in `eval/finetune/labels.jsonl`, 12 ideas disjoint from the 48 training ideas in `data/finetune/train.jsonl`). Local runs used an NVIDIA RTX 2000 Ada Laptop GPU (`bf16`); the hosted row used Groq (`openai/gpt-oss-120b`).

| Model | MAE vs human | Within 1 point | Valid JSON | Real evidence ids | Latency / score | Cost / score |
|:--|:--|:--|:--|:--|:--|:--|
| Base 1.5B (`Qwen/Qwen2.5-1.5B-Instruct`) | 2.451 | 18.1% | 40.3% | 0.0% | 7,307.7 ms | \$0.0000 (local) |
| Fine-tuned LoRA (`r=16`, 3 epochs, `out/lora/adapter`) | 0.597 | 87.5% | 100.0% | 100.0% | 13,628.3 ms | \$0.0000 (local) |
| Hosted model (Groq `openai/gpt-oss-120b`) | 1.076 | 68.1% | 100.0% | 75.0% | 1,318.8 ms | \$0.0003 |

## Training summary (`jobs/finetune/train.py`)
- **Hardware & dtype:** NVIDIA RTX 2000 Ada Generation Laptop GPU (`8 GB` VRAM), `bf16` + gradient checkpointing.
- **Settings:** `Qwen/Qwen2.5-1.5B-Instruct`, `rank=16`, `lora_alpha=32`, `lora_dropout=0.05`, `lr=2e-4`, `epochs=3` (`216` steps), `batch_size=4`, target modules `["q_proj", "k_proj", "v_proj", "o_proj"]`.
- **Measured training metrics:** `train_runtime = 200.1 s`, `train_loss = 0.272`, `eval_loss = 0.04908`, `eval_mean_token_accuracy = 98.33%`.

## Where fine-tuning did not help

- **Dimension / case:** `risk` on scraping/consent-blocker ideas (`ft_idea_052` — *Scraped Student Essay Mirror*: *"Scrapes university portals without consent and exposes private submissions"*).
- **Measured numbers:** Human ground truth = `0.5` and Groq hosted (`openai/gpt-oss-120b`) = `0.0` (error = `0.5`), whereas the fine-tuned 1.5B LoRA adapter predicted `4.0` (error = `3.5` points). Across the 72 held-out rows, `risk` had the highest per-dimension MAE for LoRA (`0.750`) compared with `competition` (`0.333`), `differentiation` (`0.500`), and `demand_pain` (`0.583`).
- **Why:** Most training rows with `>=3` sources and feasible hours had `risk = 4.0`, so the 1.5B LoRA adapter defaulted to the majority `4.0` pattern instead of isolating the rare non-consensual scraping blocker in the text. M11's hard `risk` gate and M10's retry + hosted fallback cover this in production.
