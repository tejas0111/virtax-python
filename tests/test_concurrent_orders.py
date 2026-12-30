"""Local process test for the concurrent SQLite workload's fence and drain."""

from __future__ import annotations

import json
import os
import signal
import socket
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUEST = ROOT / "guest" / "concurrent_orders.py"
sys.path.insert(0, str(ROOT))

from guest.concurrent_orders import dump_db, init_db, insert_order  # noqa: E402


def test_insert_order_identical_retry(tmp_path: Path) -> None:
    path = tmp_path / "db.sqlite"
    init_db(path)
    insert_order(path, "o-1", "original")
    insert_order(path, "o-1", "original")
    assert dump_db(path) == [("o-1", "original")]


def test_insert_order_conflicting_retry(tmp_path: Path) -> None:
    path = tmp_path / "db.sqlite"
    init_db(path)
    insert_order(path, "o-1", "original")
    with pytest.raises(ValueError, match="conflicting payload for o-1"):
        insert_order(path, "o-1", "changed")
    assert dump_db(path) == [("o-1", "original")]


def _request(port: int, request: str) -> str:
    with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
        conn.sendall((request + "\n").encode())
        with conn.makefile("r") as stream:
            return stream.readline().strip()


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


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
        # Exercise retries through both handlers before starting concurrent traffic.
        assert _request(web_port, "order retry original") == "ack retry"
        assert _request(db_port, "apply retry changed").startswith("error ")
        assert _request(web_port, "order retry changed").startswith("error db error ")
        assert _request(web_port, "order retry original") == "ack retry"
        for tier in ("db", "web", "cache"):
            assert dump_db(work / f"{tier}.sqlite") == [("retry", "original")]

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
            lambda: _read_json(work / "web-status.json").get("active") == 0,
            5, "web status did not settle to active=0",
        )
        status = _read_json(work / "web-status.json")
        assert status["active"] == 0 and status["busy"] > 0
        dump = subprocess.run(
            [sys.executable, str(GUEST), "dump", "--workdir", str(work)],
            env=env, check=True, capture_output=True, text=True,
        )
        data = json.loads(dump.stdout)
        assert data["counts"]["web"] == data["counts"]["cache"] == data["counts"]["db"]
        assert len(set(data["sha256"].values())) == 1
        assert before <= set(data["files"]["web"])

        # A busy refusal while an admitted request is in flight must not
        # decrement the admitted active counter or signal drainage.
        run2, work2 = tmp_path / "run2", tmp_path / "work2"
        run2.mkdir()
        work2.mkdir()
        (run2 / "cx.db").write_text("127.0.0.1")
        db_port2, web_port2 = _free_port(), _free_port()
        env2 = {**os.environ, "CX_RUN": str(run2), "CX_WORK": str(work2)}
        second = []
        try:
            p_db = subprocess.Popen(
                [sys.executable, str(GUEST), "db", "--workdir", str(work2),
                 "--port", str(db_port2)], env=env2,
            )
            second.append(p_db)
            _wait(lambda: (work2 / "ready-db").exists(), 20, "db2 not ready")
            p_web = subprocess.Popen(
                [sys.executable, str(GUEST), "web", "--workdir", str(work2),
                 "--port", str(web_port2), "--db-port", str(db_port2)], env=env2,
            )
            second.append(p_web)
            _wait(lambda: (work2 / "ready-web").exists(), 20, "web2 not ready")
            os.kill(p_db.pid, signal.SIGSTOP)
            held = socket.create_connection(("127.0.0.1", web_port2), timeout=5)
            held.sendall(b"order held payload\n")
            _wait(
                lambda: _read_json(work2 / "web-status.json").get("active") == 1,
                5, "admitted request not active",
            )
            (run2 / "cx.fence").write_text("")
            for i in range(3):
                with socket.create_connection(("127.0.0.1", web_port2), timeout=5) as conn:
                    conn.sendall(f"order busy-{i} p\n".encode())
                    assert conn.recv(64).startswith(b"busy ")
            _wait(
                lambda: _read_json(work2 / "web-status.json").get("busy", 0) >= 3,
                5, "busy refusals not recorded",
            )
            assert _read_json(work2 / "web-status.json")["active"] == 1
            assert not (run2 / "cx.drained").exists()
            os.kill(p_db.pid, signal.SIGCONT)
            held.settimeout(10)
            assert held.recv(64) == b"ack held\n"
            held.close()
            _wait(lambda: (run2 / "cx.drained").exists(), 5, "drain never completed")
        finally:
            for proc in reversed(second):
                proc.terminate()
            for proc in reversed(second):
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
    finally:
        for proc in reversed(procs):
            proc.terminate()
        for proc in reversed(procs):
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def test_partial_commit_recovery_from_db_log(tmp_path: Path) -> None:
    run = tmp_path / "run"
    work = tmp_path / "work"
    run.mkdir()
    work.mkdir()
    (run / "cx.db").write_text("127.0.0.1")
    for name, count in (("db", 3), ("web", 2), ("cache", 2)):
        with sqlite3.connect(work / f"{name}.sqlite") as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("CREATE TABLE orders(id TEXT PRIMARY KEY, payload TEXT)")
            for i in range(1, count + 1):
                con.execute("INSERT INTO orders VALUES (?, ?)", (f"o-{i}", f"p-{i}"))
            con.commit()
    port = _free_port()
    env = {**os.environ, "CX_RUN": str(run), "CX_WORK": str(work)}
    proc = subprocess.Popen(
        [sys.executable, str(GUEST), "db", "--workdir", str(work), "--port", str(port)],
        env=env,
    )
    try:
        _wait(lambda: (work / "ready-db").exists(), 20, "db did not become ready")
        recover = [
            sys.executable, str(GUEST), "recover", "--workdir", str(work),
            "--db-host", "127.0.0.1", "--db-port", str(port),
        ]
        first = subprocess.run(recover, env=env, capture_output=True, text=True)
        assert first.returncode == 0, first.stderr or first.stdout
        report = json.loads(first.stdout)
        assert report["before_counts"] == {"web": 2, "cache": 2, "db": 3}
        assert report["after_counts"] == {"web": 3, "cache": 3, "db": 3}
        assert report["repaired"] == {"web": 1, "cache": 1}
        assert report["equal"] is True
        assert len(set(report["digests"].values())) == 1
        # Idempotent on a second run.
        second = subprocess.run(recover, env=env, capture_output=True, text=True)
        assert second.returncode == 0
        again = json.loads(second.stdout)
        assert again["equal"] is True and again["repaired"] == {"web": 0, "cache": 0}
        # Conflicting local payload is reported, never silently overwritten.
        with sqlite3.connect(work / "web.sqlite") as con:
            con.execute("UPDATE orders SET payload = 'corrupt' WHERE id = 'o-1'")
            con.commit()
        conflict = subprocess.run(recover, env=env, capture_output=True, text=True)
        assert conflict.returncode == 1
        bad = json.loads(conflict.stdout)
        assert bad["equal"] is False and "web:o-1" in bad["conflicts"]
        assert ("o-1", "corrupt") in dump_db(work / "web.sqlite")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
