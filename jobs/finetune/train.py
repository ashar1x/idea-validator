"""M10t LoRA fine-tuning script for Qwen2.5-1.5B-Instruct (run on Colab/Kaggle GPU).

Records exact hyperparameters (rank=16, lora_alpha=32, lr=2e-4, epochs=3,
batch_size=4) and trains using Hugging Face PEFT + TRL SFTTrainer.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "base_model": "Qwen/Qwen2.5-1.5B-Instruct",
    "rank": 16,
    "lora_alpha": 32,
    "lora_dropout": 0.05,
    "learning_rate": 2e-4,
    "epochs": 3,
    "batch_size": 4,
    "max_seq_length": 1024,
    "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj"],
}


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def train_lora(
    *,
    train_path: Path,
    eval_path: Path,
    out_dir: Path,
    base_model: str = DEFAULT_CONFIG["base_model"],
    rank: int = DEFAULT_CONFIG["rank"],
    lr: float = DEFAULT_CONFIG["learning_rate"],
    epochs: int = DEFAULT_CONFIG["epochs"],
    batch_size: int = DEFAULT_CONFIG["batch_size"],
) -> None:
    """Run LoRA fine-tuning via transformers + peft + trl (requires GPU runtime)."""
    try:
        import torch  # type: ignore[import-not-found]
        from datasets import Dataset  # type: ignore[import-not-found]
        from peft import LoraConfig  # type: ignore[import-not-found]
        from transformers import (  # type: ignore[import-not-found]
            AutoModelForCausalLM,
            AutoTokenizer,
        )
        from trl import SFTConfig, SFTTrainer  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "LoRA training requires GPU dependencies: pip install transformers peft trl datasets accelerate bitsandbytes"
        ) from exc

    train_rows = load_jsonl(train_path)
    eval_rows = load_jsonl(eval_path)
    tokenizer = AutoTokenizer.from_pretrained(base_model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    def format_row(row: dict[str, Any]) -> dict[str, str]:
        return {"text": str(tokenizer.apply_chat_template(row["messages"], tokenize=False))}

    train_ds = Dataset.from_list([format_row(r) for r in train_rows])
    eval_ds = Dataset.from_list([format_row(r) for r in eval_rows])

    use_bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    dtype = torch.bfloat16 if use_bf16 else torch.float16
    model = AutoModelForCausalLM.from_pretrained(base_model, dtype=dtype, device_map="auto")
    model.enable_input_require_grads()

    peft_cfg = LoraConfig(
        r=rank,
        lora_alpha=rank * 2,
        lora_dropout=DEFAULT_CONFIG["lora_dropout"],
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=DEFAULT_CONFIG["target_modules"],
    )
    args = SFTConfig(
        output_dir=str(out_dir),
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        learning_rate=lr,
        eval_strategy="epoch",
        save_strategy="epoch",
        logging_steps=10,
        bf16=use_bf16,
        fp16=not use_bf16,
        gradient_checkpointing=True,
        max_length=DEFAULT_CONFIG["max_seq_length"],
        dataset_text_field="text",
        report_to="none",
    )
    trainer = SFTTrainer(
        model=model,
        args=args,
        train_dataset=train_ds,
        eval_dataset=eval_ds,
        processing_class=tokenizer,
        peft_config=peft_cfg,
    )
    trainer.train()
    trainer.save_model(str(out_dir / "adapter"))
    (out_dir / "training_config.json").write_text(
        json.dumps(
            {
                "base_model": base_model,
                "rank": rank,
                "lr": lr,
                "epochs": epochs,
                "batch_size": batch_size,
                "train_examples": len(train_rows),
                "eval_examples": len(eval_rows),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="M10t LoRA training script")
    parser.add_argument("--train", type=Path, default=Path("data/finetune/train.jsonl"))
    parser.add_argument("--eval", type=Path, default=Path("eval/finetune/labels.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("out/lora"))
    parser.add_argument("--base", default=DEFAULT_CONFIG["base_model"])
    parser.add_argument("--rank", type=int, default=DEFAULT_CONFIG["rank"])
    parser.add_argument("--lr", type=float, default=DEFAULT_CONFIG["learning_rate"])
    parser.add_argument("--epochs", type=int, default=DEFAULT_CONFIG["epochs"])
    parser.add_argument("--batch", type=int, default=DEFAULT_CONFIG["batch_size"])
    parser.add_argument("--dry-run", action="store_true", help="Print config and validate inputs only")
    args = parser.parse_args(argv)

    if args.dry_run:
        train_rows = load_jsonl(args.train)
        eval_rows = load_jsonl(args.eval)
        print(
            json.dumps(
                {
                    "status": "dry-run-ok",
                    "base_model": args.base,
                    "rank": args.rank,
                    "lr": args.lr,
                    "epochs": args.epochs,
                    "batch_size": args.batch,
                    "train_examples": len(train_rows),
                    "eval_examples": len(eval_rows),
                },
                indent=2,
            )
        )
        return 0

    train_lora(
        train_path=args.train,
        eval_path=args.eval,
        out_dir=args.out,
        base_model=args.base,
        rank=args.rank,
        lr=args.lr,
        epochs=args.epochs,
        batch_size=args.batch,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
