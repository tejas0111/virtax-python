#!/usr/bin/env python3
"""One TCP tier for the real three-guest acknowledged-order proof.

Modes:
  tier --tier web|db|cache --db IP --cache IP   run one listening tier
  client --web IP                               run the external order client
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import socket
import time
from pathlib import Path

BASE = Path("/var/lib/virtax-flow-tx")
FENCE = Path("/run/tx.fence")
REFUSED = Path("/run/tx.refused")
PORT = 18201
HOST = "0.0.0.0"


def parse_ledger(path: Path) -> list[int]:
    text = path.read_text() if path.exists() else ""
    if text and not text.endswith("\n"):
        raise ValueError(f"incomplete ledger: {path}")
    values = [int(line) for line in text.splitlines()]
    if values != list(range(1, len(values) + 1)):
        raise ValueError(f"non-sequential ledger: {path}")
    return values


def append(path: Path, order: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as ledger:
        ledger.write(f"{order}\n")
        ledger.flush()
        os.fsync(ledger.fileno())


def call(host: str, verb: str, order: int, timeout: float = 2.0) -> str:
    with socket.create_connection((host, PORT), timeout=timeout) as conn:
        conn.sendall(f"{verb} {order}\n".encode())
        with conn.makefile("rb") as stream:
            reply = stream.readline(64).decode()
    if not reply:
        raise ConnectionError("connection closed before reply")
    return reply.strip()


def run_tier(name: str, db: str, cache: str) -> int:
    ledger = BASE / name / "ledger"
    orders = parse_ledger(ledger)
    (BASE / "ready").parent.mkdir(parents=True, exist_ok=True)
    press = socket.socket()
    press.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    press.bind((HOST, PORT))
    press.listen(32)
    Path("/run/tx.tier.pid").write_text(str(os.getpid()))
    (BASE / "ready").write_text(str(os.getpid()))
    while True:
        conn, _ = press.accept()
        reply = "error empty"
        with conn, conn.makefile("rb") as stream:
            conn.settimeout(2)
            try:
                line = stream.readline(64).decode().strip()
                if not line:
                    continue
                verb, raw = line.split()
                order = int(raw)
                last = orders[-1] if orders else 0
                if name == "web":
                    if verb != "order":
                        raise ValueError("web expects order")
                    if FENCE.exists():
                        REFUSED.write_text(str(order))
                        reply = f"busy {order}"
                    else:
                        first = call(db, "apply", order)
                        if not first.startswith("ok"):
                            reply = first
                        else:
                            second = call(cache, "apply", order)
                            if not second.startswith("ok"):
                                reply = second
                            else:
                                if order == last + 1:
                                    append(ledger, order)
                                    orders.append(order)
                                    last = order
                                reply = (
                                    f"ack {order}" if order <= last else f"out-of-sequence {order}"
                                )
                else:
                    if verb != "apply":
                        raise ValueError("tier expects apply")
                    if order == last + 1:
                        append(ledger, order)
                        orders.append(order)
                        reply = f"ok {order}"
                    elif order == last:
                        reply = f"ok {order}"
                    else:
                        reply = f"out-of-sequence {order}"
            except Exception as error:
                reply = f"error {type(error).__name__}: {error}"
            with contextlib.suppress(OSError):
                conn.sendall((reply + "\n").encode())


def publish(orders: list[int], busy: int, retries: int, last: str) -> None:
    target = BASE / "status.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".tmp")
    temp.write_text(
        json.dumps(
            {
                "orders": orders,
                "busy": busy,
                "retries": retries,
                "last": last,
            }
        )
        + "\n"
    )
    os.replace(temp, target)


def run_client(web: str) -> int:
    orders: list[int] = []
    busy = retries = 0
    order = 1
    publish(orders, busy, retries, "")
    while True:
        try:
            reply = call(web, "order", order)
        except OSError as error:
            retries += 1
            publish(orders, busy, retries, type(error).__name__)
            time.sleep(0.01)
            continue
        if reply == f"busy {order}":
            busy += 1
            publish(orders, busy, retries, "busy")
            time.sleep(0.01)
        elif reply == f"ack {order}":
            orders.append(order)
            publish(orders, busy, retries, "ack")
            order += 1
            time.sleep(0.01)
        else:
            retries += 1
            publish(orders, busy, retries, reply[:80])
            time.sleep(0.01)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("tier", "client"))
    parser.add_argument("--tier", choices=("web", "db", "cache"))
    parser.add_argument("--db", default="")
    parser.add_argument("--cache", default="")
    parser.add_argument("--web", default="")
    args = parser.parse_args()
    if args.mode == "tier":
        if not args.tier:
            parser.error("--tier is required")
        return run_tier(args.tier, args.db, args.cache)
    if not args.web:
        parser.error("--web is required")
    return run_client(args.web)


if __name__ == "__main__":
    raise SystemExit(main())
