"""Tests for the restored-fork continuation helper logic.

The cluster proof itself lives in scripts/live_fork_continue.py; these tests
cover the pure helpers and the client-one wire behaviour without a cluster.
"""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from guest.transaction_tier import CLIENT_ORDER_TIMEOUT, call_one_order, parse_ledger  # noqa: E402


def test_parse_ledger_basic(tmp_path: Path):
    path = tmp_path / "ledger"
    path.write_text("1\n2\n3\n")
    assert parse_ledger(path) == [1, 2, 3]


def test_parse_ledger_missing_and_directory(tmp_path: Path):
    assert parse_ledger(tmp_path / "missing") == []
    assert parse_ledger(tmp_path) == []


def test_parse_ledger_non_sequential_and_torn(tmp_path: Path):
    bad = tmp_path / "bad"
    bad.write_text("1\n3\n5\n")
    with pytest.raises(ValueError, match="non-sequential ledger"):
        parse_ledger(bad)
    torn = tmp_path / "torn"
    torn.write_text("1\n2")
    with pytest.raises(ValueError, match="incomplete ledger"):
        parse_ledger(torn)


def _serve_once(reply: str) -> tuple[socket.socket, str, threading.Thread]:
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]

    def run() -> None:
        conn, _ = server.accept()
        with conn, conn.makefile("rb") as stream:
            stream.readline(64)
            conn.sendall((reply + "\n").encode())

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return server, str(port), thread


def test_call_one_order_accepts_ack():
    server, port, thread = _serve_once("ack 7")
    try:
        result = call_one_order("127.0.0.1", int(port), 7)
    finally:
        thread.join(timeout=2)
        server.close()
    assert result == {"ok": True, "order": 7, "reply": "ack 7", "accepted": True}


def test_call_one_order_rejects_out_of_sequence():
    server, port, thread = _serve_once("out-of-sequence 7")
    try:
        result = call_one_order("127.0.0.1", int(port), 7)
    finally:
        thread.join(timeout=2)
        server.close()
    assert result["ok"] is True
    assert result["accepted"] is False
    assert result["reply"] == "out-of-sequence 7"


def test_client_order_timeout_is_30s():
    """Assert the client order timeout constant is the robust 30s value."""
    assert CLIENT_ORDER_TIMEOUT == 30


def test_call_one_order_allows_longer_than_5s():
    """Assert call_one_order succeeds with a 30s timeout even when server
    delays ~6s before answering (simulating fork-resume TCP+fsync overhead)."""

    def delayed_ack(reply: str, delay: float = 5.5) -> tuple[socket.socket, int, threading.Thread]:
        """Server that waits *delay* seconds then sends *reply*.

        Returns (server_socket, port, thread) so the caller can connect.
        """
        srv = socket.socket()
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]

        def run() -> None:
            conn, _ = srv.accept()
            import time as _time
            _time.sleep(delay)
            with conn, conn.makefile("rb") as stream:
                stream.readline(64)
                conn.sendall((reply + "\n").encode())
            srv.close()

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        return srv, port, thread

    srv, port, thread = delayed_ack("ack 99", delay=5.5)
    try:
        result = call_one_order("127.0.0.1", port, 99)
        assert result["ok"] is True
        assert result["accepted"] is True
        assert result["reply"] == "ack 99"
    finally:
        thread.join(timeout=2)
        srv.close()



def _accepted(reply: dict, order: int) -> bool:
    """Check if a client-one reply is accepted with ack {order}."""
    return reply.get("accepted") is True and reply.get("reply") == f"ack {order}"


def test_accepted_basic():
    assert _accepted({"accepted": True, "reply": "ack 1"}, 1)
    assert not _accepted({"accepted": True, "reply": "ack 2"}, 1)
    assert not _accepted({"accepted": False, "reply": "ack 1"}, 1)
    assert not _accepted({"accepted": True, "reply": "out-of-sequence 1"}, 1)


def test_call_one_order_accepted_helper():
    """Explicit test that _accepted works as the live_fork_continue helper does."""
    assert _accepted({"accepted": True, "reply": "ack 42"}, 42)
    assert not _accepted({"accepted": True, "reply": "ack 41"}, 42)


def test_client_one_cli_reports_connection_failure_as_json():
    # Reserve an unused local port, then close it so the connection is refused.
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    result = subprocess.run(
        [
            sys.executable,
            "guest/transaction_tier.py",
            "client-one",
            "--web",
            "127.0.0.1",
            "--port",
            str(port),
            "--order",
            "1",
        ],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert result.returncode == 1
    data = json.loads(result.stdout)
    assert data["accepted"] is False
    assert data["order"] == 1
    assert {"ok", "order", "reply", "accepted"} <= set(data)
