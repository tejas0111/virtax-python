#!/usr/bin/env python3
"""Concurrent SQLite order workload for a real Fleet Cut proof.

Three logical tiers: web (SQLite web.orders), cache (SQLite cache.orders) and
db (SQLite db.orders on a second guest). Eight client threads keep several
requests in flight. The web guest checks an application fence on every order,
drains active requests to zero, and only then lets the guest-service hook
stop it. A direct independent point capture can catch web/cache/db at
different prefixes; Fleet Cut drains first so all three SQLite files hold the
same acknowledged set.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import socket
import socketserver
import sqlite3
import threading
import time
from pathlib import Path

WORK = Path(os.environ.get("CX_WORK", "/var/lib/virtax-flow-concurrent"))
RUN = Path(os.environ.get("CX_RUN", "/run"))
FENCE = RUN / "cx.fence"
REFUSED = RUN / "cx.refused"
DRAINED = RUN / "cx.drained"
DB_HOST_FILE = RUN / "cx.db"


def _db_paths(workdir: Path) -> dict[str, Path]:
    return {name: workdir / f"{name}.sqlite" for name in ("web", "cache", "db")}


def init_db(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.closing(sqlite3.connect(str(path), timeout=30.0)) as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=FULL")
        con.execute("CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, payload TEXT)")
        con.commit()


def insert_order(path: Path, oid: str, payload: str) -> None:
    """Commit one row with bounded busy retry on a fresh SQLite connection."""
    last: Exception | None = None
    for _ in range(200):
        try:
            with contextlib.closing(sqlite3.connect(str(path), timeout=30.0)) as con:
                con.execute("PRAGMA busy_timeout=30000")
                con.execute("PRAGMA synchronous=FULL")
                con.execute("BEGIN IMMEDIATE")
                con.execute("INSERT OR IGNORE INTO orders VALUES (?, ?)", (oid, payload))
                con.commit()
            return
        except sqlite3.OperationalError as error:
            last = error
            if "locked" not in str(error) and "busy" not in str(error):
                raise
            time.sleep(0.005)
    raise RuntimeError(f"sqlite busy: {last}")


def dump_db(path: Path) -> list[str] | None:
    if not path.is_file():
        return None
    with contextlib.closing(sqlite3.connect(str(path), timeout=30.0)) as con:
        return [row[0] for row in con.execute("SELECT id FROM orders ORDER BY id")]


def digest(ids: list[str] | None) -> str | None:
    if ids is None:
        return None
    return hashlib.sha256(("\n".join(ids) + "\n").encode()).hexdigest()


def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


class TierState:
    def __init__(self, workdir: Path) -> None:
        self.workdir = workdir
        self.lock = threading.Lock()
        self.active = 0
        self.max_active = 0
        self.busy = 0
        self.served = 0
        self.db_host = ""

    def enter(self, fenced: bool) -> bool:
        with self.lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            if fenced:
                self.busy += 1
                return False
            return True

    def leave(self) -> None:
        with self.lock:
            if self.active > 0:
                self.active -= 1
            idle = self.active == 0
        if idle and FENCE.exists():
            with contextlib.suppress(OSError):
                _write_text_atomic(DRAINED, str(self.active))

    def status(self) -> dict[str, object]:
        with self.lock:
            return {
                "active": self.active,
                "max_active": self.max_active,
                "busy": self.busy,
                "served": self.served,
            }


class ThreadedServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def _send_db(host: str, port: int, oid: str, payload: str) -> str:
    with socket.create_connection((host, port), timeout=10.0) as conn:
        conn.sendall(f"apply {oid} {payload}\n".encode())
        with conn.makefile("rb") as stream:
            return stream.readline(128).decode().strip()


def serve_web(workdir: Path, port: int, db_port: int) -> None:
    for name in ("web", "cache"):
        init_db(workdir / f"{name}.sqlite")
    state = TierState(workdir)
    db_host = DB_HOST_FILE.read_text().strip() if DB_HOST_FILE.is_file() else ""
    state.db_host = db_host
    status_path = workdir / "web-status.json"
    stopped = threading.Event()

    class Handler(socketserver.StreamRequestHandler):
        def handle(self) -> None:
            line = self.rfile.readline(4096).decode().strip()
            parts = line.split(maxsplit=2)
            if len(parts) < 2 or parts[0] != "order":
                self.wfile.write(b"error bad-request\n")
                return
            oid = parts[1]
            payload = parts[2] if len(parts) > 2 else ""
            admitted = state.enter(FENCE.exists())
            try:
                if not admitted:
                    with contextlib.suppress(OSError):
                        REFUSED.write_text(oid)
                    reply = f"busy {oid}"
                else:
                    host = DB_HOST_FILE.read_text().strip() if DB_HOST_FILE.is_file() else state.db_host
                    db_reply = ""
                    for _ in range(5):
                        try:
                            db_reply = _send_db(host, db_port, oid, payload)
                            break
                        except OSError:
                            time.sleep(0.02)
                    if db_reply != f"ok {oid}":
                        reply = f"error db {db_reply}"
                    else:
                        insert_order(workdir / "web.sqlite", oid, payload)
                        insert_order(workdir / "cache.sqlite", oid, payload)
                        with state.lock:
                            state.served += 1
                        reply = f"ack {oid}"
                with contextlib.suppress(OSError):
                    self.wfile.write((reply + "\n").encode())
            finally:
                state.leave()

    server = ThreadedServer(("0.0.0.0", port), Handler)
    (workdir / "ready-web").write_text(str(os.getpid()))
    RUN.mkdir(parents=True, exist_ok=True)
    (RUN / "cx.web.pid").write_text(str(os.getpid()))

    def monitor() -> None:
        while not stopped.wait(0.01):
            with contextlib.suppress(OSError):
                _write_text_atomic(status_path, json.dumps(state.status()))
            if FENCE.exists():
                with state.lock:
                    idle = state.active == 0
                if idle:
                    with contextlib.suppress(OSError):
                        _write_text_atomic(DRAINED, "0")

    threading.Thread(target=monitor, name="monitor", daemon=True).start()
    server.serve_forever(poll_interval=0.05)


def serve_db(workdir: Path, port: int) -> None:
    init_db(workdir / "db.sqlite")
    state = TierState(workdir)
    status_path = workdir / "db-status.json"
    stopped = threading.Event()

    class Handler(socketserver.StreamRequestHandler):
        def handle(self) -> None:
            line = self.rfile.readline(4096).decode().strip()
            parts = line.split(maxsplit=2)
            reply = "error bad-request"
            if len(parts) >= 2 and parts[0] == "apply":
                oid = parts[1]
                payload = parts[2] if len(parts) > 2 else ""
                state.enter(False)
                try:
                    insert_order(workdir / "db.sqlite", oid, payload)
                    reply = f"ok {oid}"
                except Exception as error:  # keep serving for diagnosis
                    reply = f"error {type(error).__name__}: {error}"
                finally:
                    state.leave()
            with contextlib.suppress(OSError):
                self.wfile.write((reply + "\n").encode())

    server = ThreadedServer(("0.0.0.0", port), Handler)
    (workdir / "ready-db").write_text(str(os.getpid()))
    RUN.mkdir(parents=True, exist_ok=True)
    (RUN / "cx.db.pid").write_text(str(os.getpid()))

    def monitor() -> None:
        while not stopped.wait(0.05):
            with contextlib.suppress(OSError):
                _write_text_atomic(status_path, json.dumps(state.status()))

    threading.Thread(target=monitor, name="monitor", daemon=True).start()
    server.serve_forever(poll_interval=0.05)


def run_client(workdir: Path, web: str, port: int, threads: int) -> None:
    workdir.mkdir(parents=True, exist_ok=True)
    ack_log = workdir / "acks.log"
    ack_log.write_text("")
    status_path = workdir / "client-status.json"
    lock = threading.Lock()
    counter = {"next": 1, "acked": 0, "busy": 0, "errors": 0}
    stop = threading.Event()

    def worker() -> None:
        oid: str | None = None
        number = 0
        while not stop.is_set():
            if oid is None:
                with lock:
                    number = counter["next"]
                    counter["next"] += 1
                oid = f"run-{number:08d}"
            try:
                with socket.create_connection((web, port), timeout=5.0) as conn:
                    conn.sendall(f"order {oid} payload-{number}\n".encode())
                    with conn.makefile("rb") as stream:
                        reply = stream.readline(128).decode().strip()
            except OSError as error:
                with lock:
                    counter["errors"] += 1
                    _write_text_atomic(
                        status_path, json.dumps({**counter, "last": type(error).__name__})
                    )
                time.sleep(0.01)
                continue
            if reply == f"ack {oid}":
                with lock:
                    counter["acked"] += 1
                    with ack_log.open("a", encoding="utf-8") as log:
                        log.write(f"{oid} {time.time():.6f}\n")
                        log.flush()
                    _write_text_atomic(status_path, json.dumps(counter))
                oid = None
                time.sleep(0.001)
            elif reply == f"busy {oid}":
                with lock:
                    counter["busy"] += 1
                    _write_text_atomic(status_path, json.dumps(counter))
                time.sleep(0.01)
            else:
                with lock:
                    counter["errors"] += 1
                    _write_text_atomic(
                        status_path, json.dumps({**counter, "last": reply[:80]})
                    )
                time.sleep(0.01)

    workers = [
        threading.Thread(target=worker, name=f"client-{i}", daemon=True)
        for i in range(threads)
    ]
    for thread in workers:
        thread.start()
    while True:
        time.sleep(60)


def run_dump(workdir: Path) -> int:
    paths = _db_paths(workdir)
    files = {name: dump_db(path) for name, path in paths.items() if path.is_file()}
    result = {
        "files": {name: ids or [] for name, ids in files.items()},
        "counts": {name: len(ids or []) for name, ids in files.items()},
        "sha256": {name: digest(ids) for name, ids in files.items()},
    }
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0


def run_fresh(workdir: Path, role: str, count: int, prefix: str, threads: int) -> int:
    workdir.mkdir(parents=True, exist_ok=True)
    names = ("web", "cache") if role == "web" else ("db",)
    for name in names:
        init_db(workdir / f"{name}.sqlite")
    next_index = {"n": 1}
    lock = threading.Lock()
    errors: list[str] = []

    def worker() -> None:
        while True:
            with lock:
                number = next_index["n"]
                if number > count:
                    return
                next_index["n"] += 1
            oid = f"{prefix}-{number:04d}"
            try:
                for name in names:
                    insert_order(workdir / f"{name}.sqlite", oid, f"fresh-{number}")
            except Exception as error:  # report, do not hide
                with lock:
                    errors.append(f"{oid}: {error}")

    workers = [threading.Thread(target=worker, daemon=True) for _ in range(threads)]
    for thread in workers:
        thread.start()
    for thread in workers:
        thread.join(120)
    result = {"role": role, "count": count, "errors": errors, "threads": threads}
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if not errors else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    web = sub.add_parser("web")
    web.add_argument("--workdir", type=Path, default=WORK)
    web.add_argument("--port", type=int, default=18500)
    web.add_argument("--db-port", type=int, default=18502)
    db = sub.add_parser("db")
    db.add_argument("--workdir", type=Path, default=WORK)
    db.add_argument("--port", type=int, default=18502)
    client = sub.add_parser("client")
    client.add_argument("--workdir", type=Path, default=WORK)
    client.add_argument("--web", required=True)
    client.add_argument("--port", type=int, default=18500)
    client.add_argument("--threads", type=int, default=8)
    dump = sub.add_parser("dump")
    dump.add_argument("--workdir", type=Path, default=WORK)
    fresh = sub.add_parser("fresh")
    fresh.add_argument("--workdir", type=Path, default=WORK)
    fresh.add_argument("--role", choices=("web", "db"), required=True)
    fresh.add_argument("--count", type=int, default=64)
    fresh.add_argument("--prefix", default="fresh")
    fresh.add_argument("--threads", type=int, default=8)
    args = parser.parse_args()
    if args.mode == "web":
        serve_web(args.workdir, args.port, args.db_port)
    elif args.mode == "db":
        serve_db(args.workdir, args.port)
    elif args.mode == "client":
        run_client(args.workdir, args.web, args.port, args.threads)
    elif args.mode == "dump":
        return run_dump(args.workdir)
    elif args.mode == "fresh":
        return run_fresh(args.workdir, args.role, args.count, args.prefix, args.threads)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
