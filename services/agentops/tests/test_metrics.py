"""Unit tests for the dashboard's trace aggregation.

These use synthetic records to test arithmetic only. The dashboard screenshot
is captured from real traced service calls, not from these fixtures.
"""

from __future__ import annotations

from services.agentops.src.main import aggregate


def test_empty_trace_has_no_imaginary_activity() -> None:
    metrics = aggregate([])
    assert metrics["trace_records"] == 0
    assert metrics["cost_per_verdict"] == 0.0
    assert metrics["cache_hit_rate"] == 0.0
    assert metrics["latency_ms_by_agent"] == {}
    assert metrics["fallbacks"] == 0
    assert metrics["approvals"] == 0
    assert metrics["blocked_injections"] == 0


def test_aggregate_uses_only_recorded_fields() -> None:
    records = [
        {
            "agent": "verdict_engine",
            "tool": "evaluate",
            "cost_usd": 0.5,
            "latency_ms": 20,
            "cache_hit": False,
            "output": "GO 4.2",
        },
        {
            "agent": "critic",
            "tool": "sanitize_evidence",
            "cost_usd": 0.0,
            "latency_ms": 8,
            "cache_hit": True,
            "output": "removed=2 flags=ignore_instructions",
        },
        {
            "agent": "critic",
            "tool": "input_rail",
            "cost_usd": 0.0,
            "latency_ms": 4,
            "cache_hit": False,
            "output": "reject",
        },
        {
            "agent": "scorer",
            "tool": "score",
            "cost_usd": 0.0,
            "latency_ms": 12,
            "cache_hit": False,
            "output": "hosted fallback used",
        },
        {
            "agent": "critic",
            "tool": "approve",
            "cost_usd": 0.0,
            "latency_ms": 2,
            "cache_hit": False,
            "output": "needs_approval=True approval is required",
        },
    ]
    metrics = aggregate(records)
    assert metrics["trace_records"] == 5
    assert metrics["verdicts"] == 1
    assert metrics["cost_usd_total"] == 0.5
    assert metrics["cost_per_verdict"] == 0.5
    assert metrics["cache_hits"] == 1
    assert metrics["cache_hit_rate"] == 0.2
    assert metrics["latency_ms_by_agent"]["critic"] == 4.7
    assert metrics["fallbacks"] == 1
    assert metrics["approvals"] == 1
    assert metrics["blocked_injections"] == 3
