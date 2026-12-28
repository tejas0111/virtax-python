"""Pure transaction ledger parsing edge cases."""

from __future__ import annotations

import importlib.util
import socket
import threading
import time
from pathlib import Path

import pytest


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[1] / path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("module_name", ["transaction_tier", "transaction_workload"])
def test_parse_ledger_accepts_empty_and_contiguous_records(tmp_path: Path, module_name: str) -> None:
    module = _load(module_name, f"guest/{module_name}.py")
    ledger = tmp_path / "ledger"
    assert module.parse_ledger(ledger) == []
    ledger.write_text("1\n2\n3\n")
    assert module.parse_ledger(ledger) == [1, 2, 3]


@pytest.mark.parametrize("module_name", ["transaction_tier", "transaction_workload"])
@pytest.mark.parametrize("content", ["1\n2", "1\n3\n", "1\nnot-int\n"])
def test_parse_ledger_rejects_torn_or_invalid_records(
    tmp_path: Path, module_name: str, content: str
) -> None:
    module = _load(module_name, f"guest/{module_name}.py")
    ledger = tmp_path / "ledger"
    ledger.write_text(content)
    with pytest.raises(ValueError):
        module.parse_ledger(ledger)


def _start_db_tier(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, idle_timeout: float):
    module = _load("transaction_tier", "guest/transaction_tier.py")
    base = tmp_path / "base"
    (tmp_path / "run").mkdir()
    monkeypatch.setattr(module, "BASE", base)
    monkeypatch.setattr(module, "FENCE", tmp_path / "fence")
    monkeypatch.setattr(module, "REFUSED", tmp_path / "refused")
    monkeypatch.setattr(module, "IDLE_TIMEOUT", idle_timeout)
    monkeypatch.setattr(module, "Path", lambda value: tmp_path / "run" / Path(value).name)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    thread = threading.Thread(
        target=module.run_tier,
        args=("db", "", "", port, port, port),
        daemon=True,
    )
    thread.start()
    deadline = time.monotonic() + 2
    while not (base / f"ready-{port}").exists():
        assert time.monotonic() < deadline, "tier did not become ready"
        time.sleep(0.01)
    return port


def _roundtrip(sock: socket.socket, stream, payload: bytes) -> bytes:
    sock.sendall(payload)
    return stream.readline(64).strip()


def test_run_tier_idle_timeout_closes_only_stale_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    port = _start_db_tier(tmp_path, monkeypatch, idle_timeout=0.2)
    stale = socket.create_connection(("127.0.0.1", port), timeout=2)
    stale_stream = stale.makefile("rb")
    try:
        assert _roundtrip(stale, stale_stream, b"apply 1\n") == b"ok 1"
        fresh = socket.create_connection(("127.0.0.1", port), timeout=2)
        fresh_stream = fresh.makefile("rb")
        try:
            assert _roundtrip(fresh, fresh_stream, b"apply 2\n") == b"ok 2"
        finally:
            fresh_stream.close()
            fresh.close()
        assert stale_stream.readline(64) == b""
    finally:
        stale_stream.close()
        stale.close()


def test_run_tier_persistent_client_and_idempotency_survive_idle_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    port = _start_db_tier(tmp_path, monkeypatch, idle_timeout=0.3)
    # An immediate EOF must close only that connection, not stall the accept loop.
    eof = socket.create_connection(("127.0.0.1", port), timeout=2)
    eof.close()

    sock = socket.create_connection(("127.0.0.1", port), timeout=2)
    stream = sock.makefile("rb")
    try:
        sock.sendall(b"\n")
        assert _roundtrip(sock, stream, b"apply 1\n") == b"ok 1"
        for order in range(2, 7):
            time.sleep(0.06)
            assert _roundtrip(sock, stream, f"apply {order}\n".encode()) == f"ok {order}".encode()
        time.sleep(0.06)
        assert _roundtrip(sock, stream, b"apply 6\n") == b"ok 6"
        assert _roundtrip(sock, stream, b"apply 7\n") == b"ok 7"
    finally:
        stream.close()
        sock.close()
