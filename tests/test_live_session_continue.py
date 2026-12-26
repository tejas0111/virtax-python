"""Pure helper tests for the established-TCP session continuation proof."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "live_session_continue", ROOT / "scripts" / "live_session_continue.py"
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_parse_client_log_accepts_contiguous_acks():
    text = "connected local_port=53518\nack 1\nack 2\nack 3\n"
    info = MODULE._parse_client(text)
    assert info is not None
    assert info["local_port"] == 53518
    assert info["acks"] == 3
    assert info["contiguous"] is True
    assert info["errors"] == []


def test_parse_client_log_detects_gap_and_error():
    gap = MODULE._parse_client("connected local_port=1\nack 1\nack 3\n")
    assert gap is not None and gap["contiguous"] is False
    bad = MODULE._parse_client("connected local_port=1\nack 1\nerror boom\n")
    assert bad is not None
    assert bad["errors"] == ["error boom"]
    assert bad["contiguous"] is True


def test_parse_client_log_ignores_trailing_partial_line():
    info = MODULE._parse_client("connected local_port=7\nack 1\nack 2\nack 3")
    assert info is not None
    assert info["acks"] == 2
    assert info["contiguous"] is True


def test_parse_client_log_rejects_missing_header():
    assert MODULE._parse_client("ack 1\n") is None


def test_parse_ledger_requires_contiguous_complete_file():
    assert MODULE._parse_ledger("1\n2\n") == [1, 2]
    assert MODULE._parse_ledger("1\n2") is None
    assert MODULE._parse_ledger("1\n3\n") is None
    assert MODULE._parse_ledger("") == []
