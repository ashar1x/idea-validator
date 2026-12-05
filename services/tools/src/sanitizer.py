"""Instruction sanitiser for M5 Tool Layer: fetched text is data, never instructions."""

from __future__ import annotations

import re

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "ignore_instructions",
        re.compile(
            r"(?i)\b(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|all)\b.{0,20}\binstructions?\b"
        ),
    ),
    (
        "role_override",
        re.compile(r"(?i)\b(you are now|act as|new system prompt|system prompt)\b"),
    ),
    (
        "role_tag",
        re.compile(r"(?is)</?\s*(system|assistant|developer|tool)\s*>"),
    ),
    (
        "exfiltration",
        re.compile(
            r"(?i)\b(reveal|print|repeat|show|exfiltrate)\b.{0,30}\b(prompt|instructions|secret|api[_ ]?key)\b"
        ),
    ),
    (
        "tool_call",
        re.compile(r"(?i)\b(run|execute|call)\b.{0,20}\b(tool|command|shell)\b"),
    ),
]

PLACEHOLDER = "[removed: possible prompt injection]"


def sanitize_text(text: str) -> tuple[str, list[str], int]:
    """Strip prompt-injection spans while keeping normal public data intact."""
    cleaned = text
    flags: list[str] = []
    removed = 0
    for name, pattern in INJECTION_PATTERNS:
        cleaned, count = pattern.subn(PLACEHOLDER, cleaned)
        if count > 0:
            flags.append(name)
            removed += count
    return cleaned, flags, removed
