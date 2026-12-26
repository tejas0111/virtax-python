"""Run `python rollback_orders.py serve` and issue commands from the same directory."""

import json
import os
import socket
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

SOCKET = "orders.sock"
LEDGER = Path("ack.log")
MIGRATIONS = {
    "init": "CREATE TABLE orders(id TEXT PRIMARY KEY)",
    "expand": "CREATE TABLE orders_v2(id TEXT PRIMARY KEY, channel TEXT NOT NULL)",
    "repair-dual-write": """CREATE TRIGGER mirror AFTER INSERT ON orders_v2
                            BEGIN INSERT INTO orders VALUES (new.id); END""",
    "backfill-v1": "INSERT OR IGNORE INTO orders SELECT id FROM orders_v2",
}


def command(db, mode):
    ack = None
    if mode in MIGRATIONS or mode == "write-v2":
        with db:
            db.execute("BEGIN IMMEDIATE")
            if mode in MIGRATIONS:
                db.execute(MIGRATIONS[mode])
            if mode == "init":
                ack = "order-41"
                db.execute("INSERT INTO orders VALUES (?)", (ack,))
            elif mode == "write-v2":
                ack = "order-42"
                db.execute("INSERT INTO orders_v2 VALUES (?, ?)", (ack, "web"))
        # Model an external receipt only after the SQLite commit succeeds.
        if ack:
            with LEDGER.open("a") as log:
                print(ack, file=log, flush=True)
                os.fsync(log.fileno())
    elif mode not in ("check-forward", "check-old"):
        raise ValueError(f"unknown command: {mode}")

    acknowledged = LEDGER.read_text().splitlines()
    session = db.execute("SELECT marker FROM temp.session").fetchone()[0]
    result = {"acknowledged": acknowledged, "session": session}
    if mode.startswith("check-"):
        query = "SELECT id FROM orders"
        if (
            mode == "check-forward"
            and db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='orders_v2'"
            ).fetchone()
        ):
            query += " UNION SELECT id FROM orders_v2"
        visible = [row[0] for row in db.execute(query + " ORDER BY id")]
        missing = sorted(set(acknowledged) - set(visible))
        result.update(
            {
                "visible": visible,
                "missing": missing,
                "pass": not missing,
                "reason": "missing acknowledged " + ", ".join(missing) if missing else "",
            }
        )
    return result


def serve():
    with closing(sqlite3.connect("orders.db")) as db, socket.socket(socket.AF_UNIX) as listener:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA temp_store=MEMORY")
        with db:
            db.execute("CREATE TEMP TABLE session(marker TEXT)")
            db.execute("INSERT INTO session VALUES (hex(randomblob(12)))")
        listener.bind(SOCKET)
        listener.listen()
        while True:
            conn, _ = listener.accept()
            with conn, conn.makefile("r") as request:
                try:
                    response = command(db, request.readline().strip())
                except (ValueError, sqlite3.Error, OSError) as exc:
                    response = {"error": str(exc)}
                conn.sendall(json.dumps(response, sort_keys=True).encode())


def call(mode):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(5)
        deadline = time.monotonic() + 5
        while True:
            try:
                client.connect(SOCKET)
                break
            except (FileNotFoundError, ConnectionRefusedError):
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)
        client.sendall((mode + "\n").encode())
        with client.makefile("r") as response:
            result = json.load(response)
        if "error" in result:
            raise SystemExit(result["error"])
        print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    if sys.argv[1] == "serve":
        serve()
    else:
        call(sys.argv[1])
