"""Local process test for the concurrent SQLite workload's fence and drain."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUEST = ROOT / "guest" / "concurrent_orders.py"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait(predicate, timeout: float, message: str) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError(message)


def test_concurrent_sqlite_drain_and_equality(tmp_path: Path) -> None:
    run = tmp_path / "run"
    work = tmp_path / "work"
    run.mkdir()
    work.mkdir()
    (run / "cx.db").write_text("127.0.0.1")
    db_port, web_port = _free_port(), _free_port()
    env = {**os.environ, "CX_RUN": str(run), "CX_WORK": str(work)}
    procs = []
    try:
        procs.append(subprocess.Popen(
            [sys.executable, str(GUEST), "db", "--workdir", str(work), "--port", str(db_port)],
            env=env,
        ))
        _wait(lambda: (work / "ready-db").exists(), 20, "db did not become ready")
        procs.append(subprocess.Popen(
            [sys.executable, str(GUEST), "web", "--workdir", str(work),
             "--port", str(web_port), "--db-port", str(db_port)],
            env=env,
        ))
        _wait(lambda: (work / "ready-web").exists(), 20, "web did not become ready")
        procs.append(subprocess.Popen(
            [sys.executable, str(GUEST), "client", "--workdir", str(work),
             "--web", "127.0.0.1", "--port", str(web_port), "--threads", "4"],
            env=env,
        ))
        ack_log = work / "acks.log"
        _wait(
            lambda: ack_log.exists() and len(ack_log.read_text().splitlines()) >= 25,
            30, "client did not acknowledge 25 orders",
        )
        before = {line.split()[0] for line in ack_log.read_text().splitlines()}
        (run / "cx.fence").write_text("")
        _wait(
            lambda: (run / "cx.drained").exists() and (run / "cx.refused").exists(),
            20, "fence did not drain or refuse",
        )
        _wait(
            lambda: json.loads((work / "web-status.json").read_text()).get("active") == 0,
            5, "web status did not settle to active=0",
        )
        status = json.loads((work / "web-status.json").read_text())
        assert status["active"] == 0 and status["busy"] > 0
        dump = subprocess.run(
            [sys.executable, str(GUEST), "dump", "--workdir", str(work)],
            env=env, check=True, capture_output=True, text=True,
        )
        data = json.loads(dump.stdout)
        assert data["counts"]["web"] == data["counts"]["cache"] == data["counts"]["db"]
        assert len(set(data["sha256"].values())) == 1
        assert before <= set(data["files"]["web"])
    finally:
        for proc in reversed(procs):
            proc.terminate()
        for proc in reversed(procs):
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
