"""Tests for the live three-guest transaction fleet helpers."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.live_transaction_fleet import _parse_or_none, _summary  # noqa: E402


def test_parse_or_none():
    assert _parse_or_none("") == []
    assert _parse_or_none("1\n2\n") == [1, 2]
    assert _parse_or_none("1\n2") is None
    assert _parse_or_none("1\n3\n") is None


def test_summary_lengths_and_divergence():
    ledgers = {"web": "1\n2\n", "db": "1\n2\n3\n", "cache": "1\n2\n"}
    summary = _summary(ledgers)
    assert summary["lengths"] == {"web": 2, "db": 3, "cache": 2}
    assert summary["equal"] is False
    assert summary["sha256"]["web"] == summary["sha256"]["cache"]


def test_summary_equal_requires_identical_sequential_ledgers():
    ledger = "1\n2\n3\n"
    summary = _summary({"web": ledger, "db": ledger, "cache": ledger})
    assert summary["equal"] is True
    assert summary["lengths"] == {"web": 3, "db": 3, "cache": 3}
