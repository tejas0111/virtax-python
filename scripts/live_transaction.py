#!/usr/bin/env python3
"""Real-cluster acknowledged-order proof with real points and the fleet barrier.

Runs three TCP tiers and a continuous client inside one real guest. Independent
captures (uncoordinated) are restored from real points and a fresh stack is
started from the restored ledger bytes. A real Fleet Cut through the guest
service stops the whole guest process at one moment; its restored ledgers must
agree, include every pre-cut acknowledgement, and a fresh stack started from
them must accept and durably apply the next order.

Usage:
    python scripts/live_transaction.py --api 10.40.14.123 --json transaction-live.json
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import time
from pathlib import Path
from typing import Any

import virtax_flow
from virtax_flow.fleet import fleet_cut
from virtax_flow.fleet_live import _configured, _remove_machine

SERVICE = "virtax-flow"
WORKLOAD = "/opt/transaction_workload.py"
BASE = "/var/lib/virtax-flow-tx"
TIERS = ("web", "db", "cache")
_CONFIG = {"quiesce": [], "resume": [], "hook_timeout_seconds": 4}
_STOP_WORKLOAD = """found=0
for entry in /proc/[0-9]*; do
    other=${entry#/proc/}
    [ "$other" = "$$" ] && continue
    cmd=$(tr '\\0' ' ' < "$entry/cmdline" 2>/dev/null) || continue
    case "$cmd" in *transaction_workload.py*serve*) kill -STOP "$other" || exit 1; found=1 ;; esac
done
[ "$found" = 1 ] || exit 1"""


def fence_commands() -> tuple[str, str]:
    resolve = """found=
for entry in /proc/[0-9]*; do
    other=${entry#/proc/}
    [ "$other" = "$$" ] && continue
    cmd=$(tr '\\0' ' ' < "$entry/cmdline" 2>/dev/null) || continue
    case "$cmd" in *transaction_workload.py*serve*) found=$other; break ;; esac
done
[ -n "$found" ] || exit 1
pid=$found
"""
    stop = resolve + """touch /run/tx.fence || exit 1
i=0
while [ ! -f /run/tx.refused ] && [ "$i" -lt 150 ]; do i=$((i+1)); sleep 0.02; done
[ -f /run/tx.refused ] || exit 1
kill -STOP "$pid" || exit 1
i=0
while [ "$i" -lt 100 ]; do
    while read -r key state rest; do
        [ "$key" = State: ] || continue
        if [ "$state" = T ]; then exit 0; fi
        break
    done < "/proc/$pid/status" || exit 1
    i=$((i+1)); sleep 0.02
done
exit 1"""
    resume = resolve + """rm -f /run/tx.fence /run/tx.refused || exit 1
kill -CONT "$pid" || exit 1"""
    return stop, resume


def _source() -> bytes:
    root = Path(__file__).resolve().parents[1]
    candidate = root / "guest/transaction_workload.py"
    if candidate.is_file():
        return candidate.read_bytes()
    return Path(__file__).with_name("transaction_workload.py").read_bytes()


def _read_ledgers(client, mid: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for tier in TIERS:
        try:
            found[tier] = client.machine.fs.read_text(mid, f"{BASE}/{tier}/ledger")
        except Exception as error:
            if type(error).__name__ not in ("MissingError", "FileNotFoundError"):
                found[tier] = f"<error: {error}>"
    return found


def _parse_or_none(text: str | None) -> list[int] | None:
    if text is None:
        return []
    if text and not text.endswith("\n"):
        return None
    try:
        values = [int(line) for line in text.splitlines()]
    except ValueError:
        return None
    if values != list(range(1, len(values) + 1)):
        return None
    return values


def _status(client, mid: str) -> dict[str, Any] | None:
    try:
        return json.loads(client.machine.fs.read_text(mid, f"{BASE}/status.json"))
    except Exception:
        return None


def _wait_orders(client, mid: str, minimum: int, timeout: float) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    last: dict[str, Any] | None = None
    while time.monotonic() < deadline:
        data = _status(client, mid)
        if data and data.get("error"):
            raise RuntimeError(f"workload traffic error: {data['error']}")
        if data and len(data.get("orders", [])) >= minimum:
            return data
        last = data
        time.sleep(0.05)
    raise TimeoutError(f"expected {minimum} acknowledged orders; last={last}")


def _remove_point(client, pid: str, cleanup: list[str]) -> None:
    try:
        client.point.remove(pid)
    except Exception as error:
        cleanup.append(f"remove point {pid}: {error}")


def _fork_and_probe(
    client,
    point: str,
    timeout: float,
    cleanup: list[str],
    *,
    run_next: bool,
) -> tuple[dict[str, str], dict[str, Any] | None]:
    boot = client.point.get(point).disks["boot"]
    copy = client.disk.copy(boot).id
    fork = None
    try:
        client.disk.ready(copy, strict=True, timeout=timeout)
        fork = client.machine.create(point=point, point_disk=copy, wait=False).id
        client.machine.until(fork, "running", timeout=timeout)
        # An independent point contains a running workload on resume; stop it
        # before reading ledgers or starting fresh servers from restored bytes.
        stopped = client.machine.exec(
            fork,
            ["sh", "-c", _STOP_WORKLOAD],
            timeout=min(timeout, 30.0),
        )
        if not stopped.ok:
            raise RuntimeError(
                f"could not stop restored workload: {stopped.error_text or stopped.text}"
            )
        ledgers = _read_ledgers(client, fork)
        next_result = None
        if run_next:
            result = client.machine.exec(
                fork,
                ["python3", WORKLOAD, "next", "--ports", "next"],
                timeout=min(timeout, 60.0),
            )
            line = result.text.strip().splitlines()[-1] if result.text.strip() else ""
            try:
                next_result = json.loads(line)
                next_result["exit_code"] = result.code
            except json.JSONDecodeError:
                next_result = {"result": "rejected", "exit_code": result.code,
                               "error": (result.error_text or result.text)[-400:]}
        return ledgers, next_result
    finally:
        if fork is not None:
            _remove_machine(client, fork, timeout, cleanup)
        with contextlib.suppress(Exception):
            client.disk.remove(copy)


def run(client, *, timeout: float = 180.0) -> dict[str, Any]:
    started = time.monotonic()
    build = ""
    with contextlib.suppress(Exception):
        build = str(client.cluster.version().build)
    result: dict[str, Any] = {
        "status": "failed",
        "backend": {"build": build, "simulated": build == "virtax-fake",
                    "endpoint": client.endpoint.target},
        "machine": None,
        "independent": {"points": [], "ledgers": [], "parsed": [], "torn": False, "next": None},
        "fleet": {"cut_id": None, "ledgers": None, "pre_orders": [], "post_orders": [],
                  "next": None, "consistent": False},
        "errors": [],
        "cleanup_errors": [],
        "cleanup_ok": False,
        "note": None,
        "seconds": 0.0,
    }
    errors = result["errors"]
    cleanup = result["cleanup_errors"]
    mid = None
    disk = None
    point_ids: list[str] = []
    writers: list[Any] = []
    try:
        if result["backend"]["simulated"] or not build:
            raise ValueError("live_transaction requires a real cluster build")
        if not any(s.name == SERVICE for s in client.guest_service.list()):
            result.update(
                status="unavailable",
                note=f"Guest service {SERVICE} is not registered",
                cleanup_ok=True,
                seconds=time.monotonic() - started,
            )
            return result
        stop, resume = fence_commands()
        config = {**_CONFIG, "quiesce": [stop], "resume": [resume]}
        disk = client.disk.from_image("python:3.13-slim")
        client.disk.ready(disk.id, timeout=timeout, strict=True)
        machine = client.machine.create(
            disk.id, name="tx-live", args=["sleep", "3600"],
            services=[(SERVICE, config)], wait=False, timeout=timeout,
        )
        mid = machine.id
        result["machine"] = mid
        client.machine.until(mid, "running", timeout=timeout)
        _configured(client, mid, SERVICE, timeout, config)
        client.machine.fs.write(mid, WORKLOAD, _source())
        process = client.machine.spawn(
            mid, ["python3", WORKLOAD, "serve"], keep=True
        )
        writers.append(process)
        process.end()
        # Wait for the ready file and initial acknowledgements.
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                client.machine.fs.read_text(mid, f"{BASE}/ready")
                break
            except Exception:
                time.sleep(0.05)
        else:
            raise TimeoutError("workload did not become ready")
        state = _wait_orders(client, mid, 3, timeout)

        # Independent captures while an order is visibly in flight between the
        # downstream tiers and web, so the restored ledgers can be torn.
        independent = result["independent"]
        for attempt in range(4):
            captured = client.machine.capture(mid, name="tx-independent", wait=True, timeout=timeout)
            point = captured.id
            point_ids.append(point)
            before = len(state["orders"])
            state = _wait_orders(client, mid, before + 1, timeout)
            ledgers, next_result = _fork_and_probe(
                client, point, timeout, cleanup, run_next=True
            )
            parsed_one = {tier: _parse_or_none(ledgers.get(tier)) for tier in TIERS}
            if None in parsed_one.values():
                raise RuntimeError(f"unreadable independent ledgers: {parsed_one}")
            independent["points"].append(point)
            independent["ledgers"].append(ledgers)
            independent["parsed"].append(parsed_one)
            torn = (
                parsed_one["web"] != parsed_one["db"]
                or parsed_one["db"] != parsed_one["cache"]
            )
            if torn or independent["next"] is None:
                independent["next"] = next_result
                independent["next_point"] = point
            independent["torn"] = independent["torn"] or torn
            if independent["torn"] and attempt >= 1:
                break
        independent.setdefault("parsed", [])
        if not independent["torn"]:
            errors.append("independent captures unexpectedly agreed")

        # Coordinated Fleet Cut against the same continuously writing guest.
        pre = _wait_orders(client, mid, len(state["orders"]) + 1, timeout)
        cut = fleet_cut(client, [mid], service=SERVICE, timeout=timeout)
        point_ids.extend(pid for pid in cut.points.values() if pid not in cut.removed)
        fleet = result["fleet"]
        fleet["cut_id"] = cut.cut_id
        fleet["status"] = cut.status
        fleet["pre_orders"] = pre["orders"]
        if cut.status != "consistent":
            errors.extend(cut.errors)
            cleanup.extend(cut.cleanup_errors)
        else:
            point = cut.points[mid]
            ledgers, next_result = _fork_and_probe(
                client, point, timeout, cleanup, run_next=True
            )
            fleet["ledgers"] = ledgers
            fleet["next"] = next_result
            parsed_live = {tier: _parse_or_none(ledgers.get(tier)) for tier in TIERS}
            fleet["parsed"] = parsed_live
            restored_len = len(parsed_live["web"] or [])
            post = _wait_orders(client, mid, restored_len + 2, timeout)
            fleet["post_orders"] = post["orders"]
            if None in parsed_live.values() or len({tuple(v) for v in parsed_live.values()}) != 1:
                errors.append(f"fleet ledgers disagree or are unreadable: {parsed_live}")
            else:
                restored = parsed_live["web"]
                assert restored is not None
                if not set(fleet["pre_orders"]).issubset(restored):
                    errors.append("fleet restore lost a pre-cut acknowledged order")
                if not (len(restored) <= len(fleet["post_orders"])
                        and fleet["post_orders"][: len(restored)] == restored):
                    errors.append(
                        f"fleet restore {restored} is not a prefix of {fleet['post_orders']}"
                    )
                if len(restored) >= len(fleet["post_orders"]):
                    errors.append("fleet restore was not behind post-resume acknowledgements")
                next_result = fleet["next"] or {}
                expected_order = (restored[-1] if restored else 0) + 1
                if next_result.get("result") != "accepted" or next_result.get("order") != expected_order:
                    errors.append(f"fresh fleet stack rejected/did not apply order {expected_order}: {next_result}")
                else:
                    expected = [*restored, expected_order]
                    if any(next_result["ledgers"].get(tier) != expected for tier in TIERS):
                        errors.append(f"fresh fleet stack ledgers differ: {next_result['ledgers']}")
                if not errors:
                    fleet["consistent"] = True
        if not errors:
            result["status"] = "consistent"
    except Exception as error:
        errors.append(f"{type(error).__name__}: {error}")
    finally:
        for process in writers:
            with contextlib.suppress(Exception):
                process.cancel()
        for point in dict.fromkeys(point_ids):
            _remove_point(client, point, cleanup)
        if mid:
            _remove_machine(client, mid, timeout, cleanup)
        if disk is not None:
            try:
                client.disk.remove(disk.id)
            except Exception as error:
                # _remove_machine(..., disks="all") already removes its boot disk.
                if getattr(error, "code", None) != "no-such-disk":
                    cleanup.append(f"remove disk {disk.id}: {error}")
        if cleanup:
            result["status"] = "failed"
        result["cleanup_ok"] = not cleanup
        result["seconds"] = time.monotonic() - started
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default=os.getenv("VIRTAX_API"))
    parser.add_argument("--api-key", default=os.getenv("VIRTAX_API_KEY"))
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--timeout", type=float, default=180.0)
    args = parser.parse_args()
    if not args.api:
        parser.error("--api or VIRTAX_API is required")
    with virtax_flow.connect(args.api, args.api_key, timeout=args.timeout) as client:
        result = run(client, timeout=args.timeout)
    if args.json is not None:
        args.json.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({
        "status": result["status"], "seconds": round(result["seconds"], 2),
        "torn": result["independent"]["torn"],
        "fleet_consistent": result["fleet"]["consistent"],
        "cleanup_ok": result["cleanup_ok"], "errors": result["errors"],
        "cleanup_errors": result["cleanup_errors"],
    }, indent=2))
    return 0 if result["status"] in ("consistent", "unavailable") else 1


if __name__ == "__main__":
    raise SystemExit(main())
