#!/usr/bin/env python3
"""One TCP tier for the real three-guest acknowledged-order proof.

Modes:
  tier --tier web|db|cache --db IP --cache IP   run one listening tier
  client --web IP                               run the external order client
  client-one --web IP --port PORT --order N     query one order and print JSON
  client-persistent --web IP --out FILE         keep one TCP connection and log acks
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
DEFAULT_PORT = 18201
HOST = "0.0.0.0"
CLIENT_ORDER_TIMEOUT = 30
IDLE_TIMEOUT = 10.0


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


def append(path: Path, order: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as ledger:
        ledger.write(f"{order}\n")
        ledger.flush()
        os.fsync(ledger.fileno())


def call(host: str, verb: str, order: int, timeout: float = 2.0, port: int = PORT) -> str:
    with socket.create_connection((host, port), timeout=timeout) as conn:
        conn.sendall(f"{verb} {order}\n".encode())
        with conn.makefile("rb") as stream:
            reply = stream.readline(64).decode()
    if not reply:
        raise ConnectionError("connection closed before reply")
    return reply.strip()


def _read_peers() -> tuple[str, str] | None:
    """Read /run/tx.peers for db and cache IPs if present.

    Expected format: two lines, db_ip and cache_ip.
    Returns (db_ip, cache_ip) or None if the file is absent or malformed.
    """
    peers_path = Path("/run/tx.peers")
    if not peers_path.is_file():
        return None
    lines = peers_path.read_text().splitlines()
    if len(lines) >= 2:
        db_ip = lines[0].strip()
        cache_ip = lines[1].strip()
        if db_ip and cache_ip and db_ip[0].isdigit() and cache_ip[0].isdigit():
            return (db_ip, cache_ip)
    return None


def run_tier(
    name: str,
    db: str,
    cache: str,
    port: int = PORT,
    db_port: int = PORT,
    cache_port: int = PORT,
) -> int:
    ledger = BASE / name / "ledger"
    orders = parse_ledger(ledger)
    (BASE / "ready").parent.mkdir(parents=True, exist_ok=True)
    press = socket.socket()
    press.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    press.bind((HOST, port))
    press.listen(32)
    Path("/run/tx.tier.pid").write_text(str(os.getpid()))
    (BASE / "ready").write_text(str(os.getpid()))
    (BASE / f"ready-{port}").write_text(str(os.getpid()))
    while True:
        conn, _ = press.accept()
        with conn, conn.makefile("rb") as stream:
            conn.settimeout(None)  # first line on a connection blocks
            while True:
                raw_line = None
                try:
                    raw_line = stream.readline(64)
                except (TimeoutError, OSError):
                    break  # idle timeout or socket error; close this conn, accept new one
                if not raw_line:
                    break
                reply = "error empty"
                try:
                    line = raw_line.decode().strip()
                    if not line:
                        conn.settimeout(IDLE_TIMEOUT)  # idle timeout for subsequent readline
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
                            # Re-read peers per order so a restored fork can point
                            # its inherited web process at the restored db/cache.
                            peering = _read_peers()
                            target_db, target_cache = (
                                peering if peering is not None else (db, cache)
                            )
                            first = call(target_db, "apply", order, port=db_port)
                            if not first.startswith("ok"):
                                reply = first
                            else:
                                second = call(target_cache, "apply", order, port=cache_port)
                                if not second.startswith("ok"):
                                    reply = second
                                else:
                                    if order == last + 1:
                                        append(ledger, order)
                                        orders.append(order)
                                        last = order
                                    reply = (
                                        f"ack {order}"
                                        if order <= last
                                        else f"out-of-sequence {order}"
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

                # After sending a reply, set a finite idle timeout before the next readline
                # so a stale inherited connection closes after ≤10 s and the accept loop
                # can serve newly queued clients.
                conn.settimeout(IDLE_TIMEOUT)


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
            ack_log = BASE / "ack-times.log"
            ack_log.parent.mkdir(parents=True, exist_ok=True)
            with ack_log.open("a", encoding="utf-8") as f:
                f.write(f"{order} {time.time():.6f}\n")
                f.flush()
            publish(orders, busy, retries, "ack")
            order += 1
            time.sleep(0.01)
        else:
            retries += 1
            publish(orders, busy, retries, reply[:80])
            time.sleep(0.01)


def call_one_order(web: str, port: int, order: int) -> dict[str, object]:
    """Send one order to a web tier and return a JSON result."""
    try:
        with socket.create_connection((web, port), timeout=CLIENT_ORDER_TIMEOUT) as conn:
            conn.sendall(f"order {order}\n".encode())
            with conn.makefile("rb") as stream:
                reply = stream.readline(64).decode()
        reply = reply.strip()
        if reply == f"ack {order}":
            return {"ok": True, "order": order, "reply": reply, "accepted": True}
        else:
            return {"ok": True, "order": order, "reply": reply, "accepted": reply.startswith("ack")}
    except Exception as error:
        return {"ok": False, "order": order, "reply": str(error), "accepted": False}


def run_persistent_client(web: str, port: int, out: str) -> int:
    """Keep one TCP connection; append each acknowledged order to a synced log."""
    log = Path(out)
    log.parent.mkdir(parents=True, exist_ok=True)

    def record(line: str) -> None:
        with log.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    sock = socket.create_connection((web, port), timeout=CLIENT_ORDER_TIMEOUT)
    sock.settimeout(None)
    local_port = sock.getsockname()[1]
    record(f"connected local_port={local_port}")
    stream = sock.makefile("rwb")
    order = 1
    while True:
        stream.write(f"order {order}\n".encode())
        stream.flush()
        raw = stream.readline(128)
        if not raw:
            record("error connection closed")
            return 1
        reply = raw.decode().strip()
        if reply == f"ack {order}":
            record(f"ack {order}")
            order += 1
            time.sleep(0.004)
        elif reply == f"busy {order}":
            time.sleep(0.004)
        else:
            record(f"error {reply[:80]}")
            return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("tier", "client", "client-one", "client-persistent"))
    parser.add_argument("--tier", choices=("web", "db", "cache"))
    parser.add_argument("--db", default="")
    parser.add_argument("--cache", default="")
    parser.add_argument("--web", default="")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--db-port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--cache-port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--order", type=int, required=False)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    if args.mode == "tier":
        if not args.tier:
            parser.error("--tier is required")
        return run_tier(args.tier, args.db, args.cache, args.port, args.db_port, args.cache_port)
    if args.mode == "client-one":
        if not args.web:
            parser.error("--web is required")
        if args.order is None:
            parser.error("--order is required")
        result = call_one_order(args.web, args.port, args.order)
        print(json.dumps(result, indent=2))
        return 0 if result.get("accepted") else 1
    if args.mode == "client-persistent":
        if not args.web or not args.out:
            parser.error("--web and --out are required")
        return run_persistent_client(args.web, args.port, args.out)
    if not args.web:
        parser.error("--web is required")
    return run_client(args.web)


if __name__ == "__main__":
    raise SystemExit(main())
