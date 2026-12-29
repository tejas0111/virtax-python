"""Tests for the live three-guest transaction fleet helpers."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.live_transaction_fleet import (  # noqa: E402
    _parse_ack_times,
    _parse_or_none,
    _progress_line,
    _summary,
    fence_commands,
)


def test_parse_or_none():
    assert _parse_or_none("") == []
    assert _parse_or_none("1\n2\n") == [1, 2]
    assert _parse_or_none("1\n2") is None
    assert _parse_or_none("1\n3\n") is None


def test_parse_ack_times():
    assert _parse_ack_times("") == {}
    assert _parse_ack_times("1 1.123456\n2 2.234567\n") == {1: 1.123456, 2: 2.234567}
    assert _parse_ack_times("1 1.1\nbad line\n3 3.3\n") == {1: 1.1, 3: 3.3}
    assert _parse_ack_times("a b\n") == {}


def test_back_to_back_defers_restores_and_separates_windows(monkeypatch):
    from types import SimpleNamespace

    from scripts import live_transaction_fleet as tx

    events = []
    counts = iter([2, 8])

    def capture(mid, **kwargs):
        events.append(mid)
        return SimpleNamespace(id="point-" + mid)

    def status(*args):
        events.append("sample")
        return {"orders": list(range(1, next(counts) + 1))}

    def restore(client, point, tier, *args):
        events.append("restore")
        return "".join(f"{i}\n" for i in range(1, {"web": 3, "db": 5, "cache": 6}[tier] + 1))

    monkeypatch.setattr(tx, "_client_status", status)
    monkeypatch.setattr(tx, "_restore_ledger", restore)
    monkeypatch.setattr(tx, "_fresh_next", lambda c, raw, *a: {
        "ledgers": raw, "order": 4, "reply": "out-of-sequence 4", "result": "rejected", "exit_code": 3,
    })
    ids = []
    client = SimpleNamespace(machine=SimpleNamespace(capture=capture))
    row = tx._back_to_back(client, {k: k for k in (*tx.TIERS, "client")}, ids, 10, [])
    assert events == ["sample", "web", "db", "cache", "sample", *["restore"] * 3]
    assert ids == ["point-web", "point-db", "point-cache"]
    assert row["pre_ack_missing_any"] == 0
    assert row["capture_window_acks"] == 6
    assert row["capture_window_missing_from_earliest"] == 5
    assert row["next"]["unchanged"]
    assert tx._reproduced_control(row)
    assert not tx._reproduced_control({**row, "pre_ack_missing_any": 1})
    assert not tx._reproduced_control({**row, "lengths": {"web": 3, "db": 5, "cache": 5}})
    assert not tx._reproduced_control({**row, "end_capture_acks": 4})


def test_window_acks_busy():
    """Pure helper _window: acks and busy computed correctly."""
    from scripts.live_transaction_fleet import _window

    # No new orders, no busy changes
    assert _window(5, 2, {"orders": [1, 2, 3], "busy": 2}) == {
        "cut_window_acks": 0,
        "cut_window_busy": 0,
    }

    # Two new orders observed during cut window
    assert _window(5, 2, {"orders": [1, 2, 3, 4, 5, 6, 7], "busy": 2}) == {
        "cut_window_acks": 2,
        "cut_window_busy": 0,
    }

    # Busy refusals increased by 3
    assert _window(5, 2, {"orders": [1, 2, 3], "busy": 5}) == {
        "cut_window_acks": 0,
        "cut_window_busy": 3,
    }

    # Orders and busy both increase
    assert _window(5, 1, {"orders": [1, 2, 3, 4, 5, 6, 7, 8], "busy": 4}) == {
        "cut_window_acks": 3,
        "cut_window_busy": 3,
    }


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


def test_progress_line_format():
    line = _progress_line(12.34, "Fleet Cut returned")
    assert line == "[+  12.3s] Fleet Cut returned"
    assert _progress_line(0.0, "connected") == "[+   0.0s] connected"
    stop, resume = fence_commands("web")
    assert "-STOP" in stop and "/run/tx.fence" in resume
    assert "rm -f /run/tx.fence /run/tx.refused || exit 1" in resume


def test_progress_writes_stderr_only_when_enabled(capsys):
    from types import SimpleNamespace

    from scripts import live_transaction_fleet as tx

    class FakeClient:
        endpoint = SimpleNamespace(target="10.0.0.1:7400")
        cluster = SimpleNamespace(version=lambda: SimpleNamespace(build="build-abc"))
        guest_service = SimpleNamespace(list=lambda: [])

    quiet = tx.run(FakeClient(), timeout=5)
    assert quiet["status"] == "unavailable"
    out = capsys.readouterr()
    assert out.out == "" and out.err == ""

    loud = tx.run(FakeClient(), timeout=5, progress=True)
    assert loud["status"] == "unavailable"
    out = capsys.readouterr()
    assert out.out == ""
    assert "[+" in out.err and "connected: real cluster build build-abc" in out.err
    assert "complete: status=unavailable cleanup_ok=True" in out.err

