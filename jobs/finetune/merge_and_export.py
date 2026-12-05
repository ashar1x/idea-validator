"""Merge trained LoRA adapter into base model and prepare serving export."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def merge_adapter(base_model: str, adapter_dir: Path, out_dir: Path) -> None:
    try:
        from peft import PeftModel  # type: ignore[import-not-found]
        from transformers import AutoModelForCausalLM, AutoTokenizer  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Merging requires transformers and peft installed in the GPU/export environment."
        ) from exc

    base = AutoModelForCausalLM.from_pretrained(base_model)
    merged = PeftModel.from_pretrained(base, str(adapter_dir)).merge_and_unload()
    out_dir.mkdir(parents=True, exist_ok=True)
    merged.save_pretrained(str(out_dir))
    AutoTokenizer.from_pretrained(base_model).save_pretrained(str(out_dir))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Merge LoRA adapter into base model")
    parser.add_argument("--base", default="Qwen/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--adapter", type=Path, default=Path("out/lora/adapter"))
    parser.add_argument("--out", type=Path, default=Path("out/merged"))
    args = parser.parse_args(argv)
    merge_adapter(args.base, args.adapter, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
