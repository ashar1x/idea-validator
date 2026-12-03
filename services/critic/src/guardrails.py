"""M12 Critic and Guardrails.

Four jobs, each a pure function so the rules are testable and reproducible:

``check_claim``      a claim is accepted only if every evidence id it cites was
                     retrieved in this run and the claim shares content terms with
                     those quotes. Missing ids are a fabricated citation.
``sanitize_evidence`` fetched text is DATA. Any span that looks like an instruction
                     is removed before a scorer or model sees it, and the pattern
                     name is recorded. The text is never executed as a prompt.
``rail_input``       user input is checked for length, control characters and
                     instruction-like text before a run starts. Rejected, not patched.
``check_budget``     work above the spend limit needs an explicit approval flag.

The rules are lexical on purpose. They are not an entailment model: a legitimate
paraphrase can be rejected, and the report lists that as a known limit. What they
do catch reliably is a claim that cites evidence the run never retrieved.
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from schemas.models import (
    BudgetDecision,
    BudgetRequest,
    ClaimCheckRequest,
    ClaimCheckResult,
    EvidenceItem,
    InputRailRequest,
    InputRailResult,
    SanitizeRequest,
    SanitizeResult,
)

CONFIG_PATH = Path(
    os.getenv(
        "GUARDRAIL_CONFIG",
        Path(__file__).resolve().parents[3] / "config" / "guardrails.yaml",
    )
)

# Words that carry no claim content. Kept small and explicit so the rule is visible.
STOPWORDS = frozenset(
    """a an and are as at be been before but by can could describe do does for from
    have has had how in into is it its may might more most no not of on or over
    same should so some such than that the their them then there these they this
    those to too under up very was were what when where which while who will with
    would""".split()
)

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@lru_cache(maxsize=1)
def load_config() -> dict[str, Any]:
    with open(CONFIG_PATH, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _patterns(config: dict[str, Any]) -> list[tuple[str, re.Pattern[str]]]:
    return [
        (item["name"], re.compile(item["regex"]))
        for item in config["injection"]["patterns"]
    ]


def _terms(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {word for word in words if len(word) >= 3 and word not in STOPWORDS}


def detect_injection(text: str, config: dict[str, Any] | None = None) -> list[str]:
    """Return the names of instruction-like patterns found in untrusted text."""
    config = config or load_config()
    return [name for name, pattern in _patterns(config) if pattern.search(text)]


def scrub_text(
    text: str, config: dict[str, Any] | None = None
) -> tuple[str, list[str], int]:
    """Replace instruction-like spans with a marker and report what was removed."""
    config = config or load_config()
    cleaned = text
    flags: list[str] = []
    removed = 0
    for name, pattern in _patterns(config):
        cleaned, count = pattern.subn("[removed: possible prompt injection]", cleaned)
        if count:
            flags.append(name)
            removed += count
    return cleaned, flags, removed


def sanitize_evidence(
    request: SanitizeRequest, config: dict[str, Any] | None = None
) -> SanitizeResult:
    """Treat every quote as data; never let fetched text issue instructions."""
    config = config or load_config()
    items: list[EvidenceItem] = []
    flags: list[str] = []
    removed = 0
    for item in request.evidence:
        quote, item_flags, item_removed = scrub_text(item.quote, config)
        if item_flags:
            flags.extend(f"{item.evidence_id}:{name}" for name in item_flags)
            removed += item_removed
        items.append(item.model_copy(update={"quote": quote}))
    return SanitizeResult(evidence=items, flags=flags, removed=removed, is_data=True)


def rail_input(
    request: InputRailRequest, config: dict[str, Any] | None = None
) -> InputRailResult:
    """Check user input before a run. Rejection is explicit; input is not guessed at."""
    config = config or load_config()
    limit = min(request.max_chars, int(config["input_rail"]["max_chars"]))
    text = request.text.strip()
    flags: list[str] = []

    if not text:
        return InputRailResult(allowed=False, text=request.text, reason="input is empty")
    if len(request.text) > limit:
        flags.append("too_long")
    if _CONTROL_CHARS.search(request.text):
        flags.append("control_chars")
    flags.extend(detect_injection(request.text, config))

    if flags:
        return InputRailResult(
            allowed=False,
            text=request.text,
            flags=flags,
            reason="input rail rejected the request: " + ", ".join(flags),
        )
    return InputRailResult(allowed=True, text=request.text)


def check_claim(
    request: ClaimCheckRequest, config: dict[str, Any] | None = None
) -> ClaimCheckResult:
    """Accept a claim only when its citations exist in this run's evidence."""
    config = config or load_config()
    by_id = {item.evidence_id: item for item in request.evidence}
    cited = [evidence_id for evidence_id in request.cited_evidence_ids if evidence_id in by_id]
    missing = [evidence_id for evidence_id in request.cited_evidence_ids if evidence_id not in by_id]
    claim_terms = _terms(request.claim)
    evidence_terms: set[str] = set()
    for evidence_id in cited:
        evidence_terms |= _terms(by_id[evidence_id].quote)

    overlap = len(claim_terms & evidence_terms) / len(claim_terms) if claim_terms else 0.0
    overlap = round(overlap, 4)
    flags = detect_injection(request.claim, config)
    min_overlap = float(config["claims"]["min_overlap"])

    if not request.cited_evidence_ids:
        reason = "claim cites no evidence: unsupported claim"
        supported = False
    elif missing:
        reason = "claim cites evidence that was not retrieved in this run: " + ", ".join(missing)
        supported = False
    elif overlap < min_overlap:
        reason = (
            f"claim shares {overlap:.0%} of its content terms with the cited evidence "
            f"(minimum {min_overlap:.0%})"
        )
        supported = False
    else:
        reason = f"claim cites {len(cited)} retrieved item(s), overlap {overlap:.0%}"
        supported = True

    return ClaimCheckResult(
        claim=request.claim,
        supported=supported,
        cited_evidence_ids=cited,
        missing_evidence_ids=missing,
        overlap=overlap,
        flags=flags,
        reason=reason,
    )


def check_budget(
    request: BudgetRequest, config: dict[str, Any] | None = None
) -> BudgetDecision:
    """Spending above the limit requires an explicit approval flag."""
    config = config or load_config()
    limit = (
        request.limit_usd
        if request.limit_usd is not None
        else float(config["budget"]["limit_usd"])
    )
    if request.estimated_usd <= limit:
        return BudgetDecision(
            allowed=True,
            needs_approval=False,
            reason=f"estimated ${request.estimated_usd:.2f} is within the ${limit:.2f} limit",
        )
    if request.approved:
        return BudgetDecision(
            allowed=True,
            needs_approval=False,
            reason=f"estimated ${request.estimated_usd:.2f} exceeds ${limit:.2f} and was approved",
        )
    return BudgetDecision(
        allowed=False,
        needs_approval=True,
        reason=(
            f"estimated ${request.estimated_usd:.2f} exceeds the ${limit:.2f} limit; "
            "explicit approval is required"
        ),
    )
