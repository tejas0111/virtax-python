#!/usr/bin/env python3
"""In-guest web/db/cache acknowledged-order workload for a real Fleet Cut proof.

All three tiers and the traffic client run in one guest process. The guest
service fence creates /run/tx.fence, waits for the client to record a busy
refusal, then SIGSTOPs this process; Resume removes the fence and SIGCONTs it.
Ledger files live under /var/lib/virtax-flow-tx/<tier>/ledger so a real point
restores them. `next` starts fresh servers on new ports from restored ledger
bytes and sends the next order, matching the local transaction demo.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import socket
import sys
import threading
import time
from pathlib import Path

BASE = Path("/var/lib/virtax-flow-tx")
FENCE = Path("/run/tx.fence")
REFUSED = Path("/run/tx.refused")
DEFAULT_PORTS = {"web": 18201, "db": 18202, "cache": 18203}
HOST = "127.0.0.1"


def parse_ledger(path: Path) -> list[int]:
    if not path.is_file():
        return []
    text = path.read_text()
    if text and not text.endswith("\n"):
        raise ValueError(f"incomplete ledger: {path}")
    values = [int(line) for line in text.splitlines()]
    if values != list(range(1, len(values) + 1)):
        raise ValueError(f"non-sequential ledger: {path}")
    return values


def append_record(path: Path, order: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as ledger:
        ledger.write(f"{order}\n")
        ledger.flush()
        os.fsync(ledger.fileno())


def request(port: int, verb: str, order: int, timeout: float = 2.0) -> str:
    with socket.create_connection((HOST, port), timeout=timeout) as conn:
        conn.sendall(f"{verb} {order}\n".encode())
        with conn.makefile("rb") as stream:
            reply = stream.readline(64).decode()
    if not reply:
        raise ConnectionError("connection closed before reply")
    return reply.strip()


class Tier:
    def __init__(self, name: str, port: int, peers: dict[str, int]):
        self.name = name
        self.port = port
        self.peers = peers
        self.ledger = BASE / name / "ledger"
        self.orders = parse_ledger(self.ledger)
        self.sock = socket.socket()
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((HOST, port))
        self.sock.listen(16)
        self.thread = threading.Thread(target=self._serve, name=f"tier-{name}", daemon=True)

    def start(self) -> None:
        self.thread.start()

    def _serve(self) -> None:
        while True:
            conn, _ = self.sock.accept()
            with conn, conn.makefile("rb") as stream:
                conn.settimeout(2)
                try:
                    line = stream.readline(64).decode().strip()
                    if not line:
                        continue
                    verb, raw = line.split()
                    order = int(raw)
                    if self.name == "web":
                        if verb != "order":
                            raise ValueError("unexpected web verb")
                        if FENCE.exists():
                            REFUSED.write_text(str(order))
                            reply = f"busy {order}"
                        else:
                            ok = request(self.peers["db"], "apply", order)
                            if not ok.startswith("ok"):
                                reply = ok
                            else:
                                ok = request(self.peers["cache"], "apply", order)
                                if not ok.startswith("ok"):
                                    reply = ok
                                else:
                                    # A visible in-flight window lets an independent
                                    # capture reliably catch db/cache ahead of web.
                                    (BASE / "inflight").write_text(str(order))
                                    time.sleep(0.4)
                                    last = self.orders[-1] if self.orders else 0
                                    if order == last + 1:
                                        append_record(self.ledger, order)
                                        self.orders.append(order)
                                    if order <= (self.orders[-1] if self.orders else 0):
                                        reply = f"ack {order}"
                                    else:
                                        reply = f"out-of-sequence {order}"
                                    (BASE / "inflight").unlink(missing_ok=True)
                    else:
                        if verb != "apply":
                            raise ValueError("unexpected tier verb")
                        last = self.orders[-1] if self.orders else 0
                        if order == last + 1:
                            append_record(self.ledger, order)
                            self.orders.append(order)
                            reply = f"ok {order}"
                        elif order == last:
                            reply = f"ok {order}"
                        else:
                            reply = f"out-of-sequence {order}"
                except Exception as error:  # keep serving for diagnosis
                    reply = f"error {type(error).__name__}: {error}"
                with contextlib.suppress(OSError):
                    conn.sendall((reply + "\n").encode())


def status_path() -> Path:
    return BASE / "status.json"


def publish_status(orders: list[int], busy: int, error: str | None) -> None:
    tmp = status_path().with_suffix(".tmp")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps({"orders": orders, "busy": busy, "error": error}) + "\n")
    os.replace(tmp, status_path())


def serve(ports: dict[str, int]) -> int:
    BASE.mkdir(parents=True, exist_ok=True)
    for tier in ("web", "db", "cache"):
        (BASE / tier).mkdir(parents=True, exist_ok=True)
    tiers = {name: Tier(name, ports[name], ports) for name in ("db", "cache", "web")}
    for tier in tiers.values():
        tier.start()
    Path("/run/tx.pid").write_text(str(os.getpid()))
    orders: list[int] = []
    busy = 0
    publish_status(orders, busy, None)
    (BASE / "ready").write_text(str(os.getpid()))

    def traffic() -> None:
        nonlocal busy
        order = 1
        while True:
            try:
                reply = request(ports["web"], "order", order)
            except OSError:
                time.sleep(0.01)
                continue
            if reply == f"busy {order}":
                busy += 1
                publish_status(orders, busy, None)
                time.sleep(0.005)
            elif reply == f"ack {order}":
                orders.append(order)
                publish_status(orders, busy, None)
                order += 1
                time.sleep(0.005)
            else:
                publish_status(orders, busy, f"order {order}: {reply}")
                time.sleep(0.02)

    threading.Thread(target=traffic, name="traffic", daemon=True).start()
    while True:
        time.sleep(60)


def next_order(ports: dict[str, int]) -> int:
    FENCE.unlink(missing_ok=True)
    REFUSED.unlink(missing_ok=True)
    (BASE / "inflight").unlink(missing_ok=True)
    raw: dict[str, str] = {}
    try:
        for name in ("web", "db", "cache"):
            path = BASE / name / "ledger"
            raw[name] = path.read_text() if path.exists() else ""
            parse_ledger(path)
    except ValueError as error:
        result = {"result": "rejected", "reason": str(error), "ledgers": raw}
        print(json.dumps(result), flush=True)
        return 3
    tiers = {name: Tier(name, ports[name], ports) for name in ("db", "cache", "web")}
    for tier in tiers.values():
        tier.start()
    web_orders = parse_ledger(BASE / "web" / "ledger")
    order = (web_orders[-1] if web_orders else 0) + 1
    reply = ""
    for _ in range(40):
        try:
            reply = request(ports["web"], "order", order)
            break
        except OSError:
            time.sleep(0.05)
    result = {
        "order": order,
        "reply": reply,
        "result": "accepted" if reply == f"ack {order}" else "rejected",
        "ledgers": {
            name: parse_ledger(BASE / name / "ledger") for name in ("web", "db", "cache")
        },
    }
    print(json.dumps(result), flush=True)
    return 0 if result["result"] == "accepted" else 3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("serve", "next"))
    parser.add_argument("--ports", choices=("default", "next"), default="default")
    args = parser.parse_args()
    ports = (
        {"web": 18401, "db": 18402, "cache": 18403}
        if args.ports == "next" else DEFAULT_PORTS
    )
    if args.mode == "serve":
        return serve(ports)
    return next_order(ports)


if __name__ == "__main__":
    sys.exit(main())
