#!/usr/bin/env python3
"""Real-cluster restored-fork continuation proof.

A Fleet Cut stops the three tier guests (web, db, cache) mid-traffic and takes
one real point per tier.  This proof restores every point into a real fork,
checks the restored process is still frozen, points the restored web tier at
the restored db/cache forks via /run/tx.peers, resumes each fork through the
real guest service /virtax.flow.State/Resume call, and then has the external
client send the next order straight to the restored web fork.  All three fork
ledgers must durably accept that order, and the original fleet must keep
running untouched.

Usage:
    python scripts/live_fork_continue.py --api 10.40.14.123 --json fork-continue-live.json
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any

from live_transaction_fleet import (
    BASE,
    SERVICE,
    TIER_SCRIPT,
    TIERS,
    _client_status,
    _ip,
    _parse_or_none,
    _read_tier_ledger,
    _remove,
    _remove_machine,
    _resolve,
    _source,
    _wait_orders,
    fence_commands,
)

import virtax_flow
from virtax_flow.fleet import fleet_cut
from virtax_flow.fleet_live import _configured

_IP = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")
PORT = 18201


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _state(client, mid: str, tier: str) -> str:
    """Return the restored tier process state letter from /proc/<pid>/status."""
    code = _resolve(tier) + "awk '/^State:/ {print $2}' \"/proc/$pid/status\""
    result = client.machine.exec(mid, ["sh", "-c", code], timeout=30)
    return result.text.strip() if result.ok else ""


def _hooks(client, mid: str, timeout: float) -> dict[str, Any]:
    raw = client.machine.call(mid, SERVICE, "/virtax.flow.State/Hooks", timeout=timeout)
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"{mid}: invalid Hooks reply")
    return data


def _resume(client, mid: str, cut_id: str, timeout: float) -> dict[str, Any]:
    raw = client.machine.call(
        mid,
        SERVICE,
        "/virtax.flow.State/Resume",
        json.dumps({"cut": cut_id}).encode(),
        timeout=timeout,
    )
    reply = json.loads(raw)
    if not isinstance(reply, dict) or reply.get("ok") is not True:
        raise ValueError(f"{mid}: Resume refused: {reply}")
    return reply


def _fork(
    client, point: str, timeout: float, disks: list[str],
    fork_mids: dict[str, str], tier: str,
) -> str:
    boot = client.point.get(point).disks["boot"]
    copy = client.disk.copy(boot).id
    disks.append(copy)
    client.disk.ready(copy, strict=True, timeout=timeout)
    fork = client.machine.create(point=point, point_disk=copy, wait=False, timeout=timeout).id
    fork_mids[tier] = fork
    client.machine.until(fork, "running", timeout=timeout)
    return fork


def _set_peers(client, mid: str, db_ip: str, cache_ip: str) -> None:
    for value in (db_ip, cache_ip):
        if not _IP.match(value):
            raise ValueError(f"invalid fork peer address: {value!r}")
    result = client.machine.exec(
        mid,
        ["sh", "-c", f"printf '%s\\n%s\\n' '{db_ip}' '{cache_ip}' > /run/tx.peers"],
        timeout=30,
    )
    if not result.ok:
        raise RuntimeError(f"could not write /run/tx.peers: {result.error_text}")


def _client_one(client, client_mid: str, web_ip: str, order: int) -> dict[str, Any]:
    result = client.machine.exec(
        client_mid,
        [
            "python3",
            TIER_SCRIPT,
            "client-one",
            "--web",
            web_ip,
            "--port",
            str(PORT),
            "--order",
            str(order),
        ],
        timeout=90,
    )
    lines = result.text.strip().splitlines()
    if not lines:
        return {"accepted": False, "reply": "no output", "stderr": result.error_text}
    text = result.text.strip()
    data: Any = None
    try:
        data = json.loads(text)
    except ValueError:
        start = text.find("{")
        if start >= 0:
            with contextlib.suppress(ValueError):
                data = json.loads(text[start:])
    if not isinstance(data, dict):
        return {"accepted": False, "reply": lines[-1][:200], "stderr": result.error_text}
    data["exit_code"] = result.code
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default=os.getenv("VIRTAX_API"))
    parser.add_argument("--api-key", default=os.getenv("VIRTAX_API_KEY"))
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()
    if not args.api:
        parser.error("--api or VIRTAX_API is required")

    started = time.monotonic()
    build = ""
    client = None

    result: dict[str, Any] = {
        "status": "failed",
        "build": build,
        "simulated": build == "virtax-fake",
        "endpoint": "",
        "machines": {},
        "cut_id": None,
        "points": {},
        "fork_ids": {},
        "fork_ips": {},
        "restored": {"lengths": {}, "sha256": {}, "equal": False},
        "hooks_before_resume_ok": False,
        "stopped_before_resume": False,
        "resume_replies": {},
        "running_after_resume": False,
        "order": None,
        "client_reply": None,
        "accepted": False,
        "final": {"lengths": {}, "sha256": {}, "equal": False, "contains_order": False},
        "fork_ledgers_equal": False,
        "original_before": None,
        "original_after": None,
        "original_unaffected": False,
        "errors": [],
        "cleanup_errors": [],
        "cleanup_ok": False,
        "seconds": 0.0,
    }
    errors = result["errors"]
    cleanup = result["cleanup_errors"]
    network = None
    machines: dict[str, str] = {}
    disks: list[str] = []
    processes: list[Any] = []
    point_ids: list[str] = []
    fork_mids: dict[str, str] = {}

    try:
        client = virtax_flow.connect(args.api, args.api_key, timeout=args.timeout)
        build = str(client.cluster.version().build)
        result["build"] = build
        result["simulated"] = build == "virtax-fake"
        result["endpoint"] = client.endpoint.target
        if result["simulated"] or not build:
            raise ValueError("live_fork_continue requires a real cluster build")

        if not any(s.name == SERVICE for s in client.guest_service.list()):
            result.update(
                status="unavailable",
                note=f"Guest service {SERVICE} is not registered",
                cleanup_ok=True,
                seconds=time.monotonic() - started,
            )
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps(result, indent=2) + "\n")
            return 0

        network = client.network.create(name="tx3-fork-net")
        result["endpoint"] = client.endpoint.target
        configs = {tier: fence_commands(tier) for tier in TIERS}
        for name in (*TIERS, "client"):
            boot = client.disk.from_image("python:3.13-slim")
            disks.append(boot.id)
            client.disk.ready(boot.id, timeout=args.timeout, strict=True)
            kwargs: dict[str, Any] = {}
            if name != "client":
                stop, resume = configs[name]
                kwargs["services"] = [
                    (
                        SERVICE,
                        {
                            "quiesce": [stop],
                            "resume": [resume],
                            "hook_timeout_seconds": 4,
                        },
                    )
                ]
            machine = client.machine.create(
                boot.id,
                name=f"tx3-fork-{name}",
                args=["sleep", "3600"],
                devices=[client.machine.device.net("eth0", network.id)],
                wait=False,
                timeout=args.timeout,
                **kwargs,
            )
            machines[name] = machine.id
            result["machines"][name] = machine.id
        for name in (*TIERS, "client"):
            client.machine.until(machines[name], "running", timeout=args.timeout)

        addresses = {tier: _ip(client, machines[tier]) for tier in TIERS}
        for tier in TIERS:
            stop, resume = configs[tier]
            config = {
                "quiesce": [stop],
                "resume": [resume],
                "hook_timeout_seconds": 4,
            }
            _configured(client, machines[tier], SERVICE, args.timeout, config)
            client.machine.fs.write(machines[tier], TIER_SCRIPT, _source("transaction_tier.py"))
            tier_args = ["python3", TIER_SCRIPT, "tier", "--tier", tier]
            if tier == "web":
                tier_args += ["--db", addresses["db"], "--cache", addresses["cache"]]
            process = client.machine.spawn(machines[tier], tier_args, keep=True)
            processes.append(process)
            process.end()
            deadline = time.monotonic() + args.timeout
            while time.monotonic() < deadline:
                try:
                    client.machine.fs.read_text(machines[tier], f"{BASE}/ready")
                    break
                except Exception:
                    time.sleep(0.05)
            else:
                raise TimeoutError(f"{tier} did not become ready")

        client.machine.fs.write(machines["client"], TIER_SCRIPT, _source("transaction_tier.py"))
        process = client.machine.spawn(
            machines["client"],
            ["python3", TIER_SCRIPT, "client", "--web", addresses["web"]],
            keep=True,
        )
        processes.append(process)
        process.end()

        state = _wait_orders(client, machines["client"], 200, args.timeout)
        _wait_orders(client, machines["client"], len(state["orders"]) + 1, args.timeout)

        cut = fleet_cut(
            client, [machines[tier] for tier in TIERS], service=SERVICE, timeout=args.timeout
        )
        result["cut_id"] = cut.cut_id
        result["points"] = {tier: cut.points[machines[tier]] for tier in TIERS}
        point_ids.extend(pid for pid in cut.points.values() if pid not in cut.removed)
        if cut.status != "consistent":
            errors.append(f"Fleet Cut: {cut.status}")
            errors.extend(cut.errors)
            cleanup.extend(cut.cleanup_errors)
        else:
            for tier in TIERS:
                fork_mid = _fork(
                    client, cut.points[machines[tier]], args.timeout, disks, fork_mids, tier
                )
                result["fork_ids"][tier] = fork_mid
                result["fork_ips"][tier] = _ip(client, fork_mid)

            # Read restored ledgers from the frozen forks; they must already match.
            raw = {tier: _read_tier_ledger(client, fork_mids[tier], tier) for tier in TIERS}
            parsed = {tier: _parse_or_none(raw[tier]) for tier in TIERS}
            result["restored"] = {
                "lengths": {t: (None if parsed[t] is None else len(parsed[t])) for t in TIERS},
                "sha256": {t: _sha(raw[t]) for t in TIERS},
                "equal": (
                    len(set(raw.values())) == 1
                    and None not in parsed.values()
                    and len({tuple(v or []) for v in parsed.values()}) == 1
                ),
            }
            if not result["restored"]["equal"] or not parsed["web"]:
                raise ValueError(f"fork restored ledgers unusable: {result['restored']}")
            restored_list = parsed["web"]
            restored_all = {tier: list(parsed[tier] or []) for tier in TIERS}

            # Every restored fork must still own the cut, be quiesced and frozen.
            hooks_ok = True
            stopped_ok = True
            for tier in TIERS:
                data = _hooks(client, fork_mids[tier], args.timeout)
                if data.get("cut") != cut.cut_id or data.get("quiesced") is not True:
                    hooks_ok = False
                    errors.append(f"fork {tier}: cut/quiesced mismatch: {data.get('cut')}")
                if _state(client, fork_mids[tier], tier) != "T":
                    stopped_ok = False
                    errors.append(f"fork {tier}: process not stopped before Resume")
            result["hooks_before_resume_ok"] = hooks_ok
            result["stopped_before_resume"] = stopped_ok

            # Point the restored web tier at the restored db/cache fork addresses.
            _set_peers(
                client,
                fork_mids["web"],
                result["fork_ips"]["db"],
                result["fork_ips"]["cache"],
            )

            # Resume every fork through the real guest service state machine.
            resumed = True
            for tier in TIERS:
                try:
                    reply = _resume(client, fork_mids[tier], cut.cut_id, args.timeout)
                    result["resume_replies"][tier] = reply
                except Exception as error:
                    resumed = False
                    errors.append(f"fork {tier}: {error}")
            if resumed:
                deadline = time.monotonic() + 10
                running = False
                while time.monotonic() < deadline:
                    states = {tier: _state(client, fork_mids[tier], tier) for tier in TIERS}
                    if all(state in ("R", "S", "D") for state in states.values()):
                        running = True
                        break
                    time.sleep(0.05)
                result["running_after_resume"] = running
                if not running:
                    errors.append("restored fork processes did not leave stopped state")

            next_order = len(restored_list) + 1
            result["order"] = next_order

            orig_web_raw = _read_tier_ledger(client, machines["web"], "web")
            orig_before = _parse_or_none(orig_web_raw)
            result["original_before"] = None if orig_before is None else len(orig_before)

            if not errors:
                first_reply = _client_one(
                    client, machines["client"], result["fork_ips"]["web"], next_order
                )
                result["first_client_reply"] = first_reply

                def _accepted(reply: dict, order: int) -> bool:
                    return reply.get("accepted") is True and reply.get("reply") == f"ack {order}"

                if _accepted(first_reply, next_order):
                    result["accepted"] = True
                    result["client_reply"] = first_reply
                else:
                    # Poll fork ledgers for up to 60s; the order is idempotent
                    # (db/cache reply ok when order == last, web ack when order <= last).
                    ledger_deadline = time.monotonic() + 60
                    while time.monotonic() < ledger_deadline:
                        raw = {
                            tier: _read_tier_ledger(client, fork_mids[tier], tier) for tier in TIERS
                        }
                        parsed = {tier: _parse_or_none(raw[tier]) for tier in TIERS}
                        if all(
                            parsed[tier] == [*restored_all[tier], next_order] for tier in TIERS
                        ):
                            break
                        time.sleep(0.05)
                    # Retry _client_one once; the order is idempotent.
                    retry = _client_one(
                        client, machines["client"], result["fork_ips"]["web"], next_order
                    )
                    result["client_reply"] = retry
                    if _accepted(retry, next_order):
                        result["accepted"] = True
                    else:
                        errors.append(
                            f"restored web fork rejected order {next_order}: {retry}"
                        )
                # Wait for all three fork ledgers to persist the order.
                final_raw: dict[str, str] = {}
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    final_raw = {
                        tier: _read_tier_ledger(client, fork_mids[tier], tier) for tier in TIERS
                    }
                    final_parsed = {tier: _parse_or_none(final_raw[tier]) for tier in TIERS}
                    if all(
                        final_parsed[tier] == [*restored_all[tier], next_order] for tier in TIERS
                    ):
                        break
                    time.sleep(0.05)
                final_parsed = {tier: _parse_or_none(final_raw[tier]) for tier in TIERS}
                final_lengths = {
                    tier: (None if final_parsed[tier] is None else len(final_parsed[tier]))
                    for tier in TIERS
                }
                equal = (
                    len(set(final_raw.values())) == 1
                    and None not in final_parsed.values()
                    and len({tuple(v or []) for v in final_parsed.values()}) == 1
                )
                contains = all((final_parsed[tier] or [])[-1:] == [next_order] for tier in TIERS)
                result["final"] = {
                    "lengths": final_lengths,
                    "sha256": {t: _sha(final_raw[t]) for t in TIERS},
                    "equal": equal,
                    "contains_order": contains,
                }
                result["fork_ledgers_equal"] = equal
                if not equal:
                    errors.append(f"fork ledgers disagree after order {next_order}")
                if not contains or any(final_lengths[tier] != next_order for tier in TIERS):
                    errors.append(
                        f"fork ledgers did not durably record order {next_order}: {final_lengths}"
                    )

                # Original fleet must remain a valid sequential history and its
                # external client must still be making progress.
                orig_after_raw = _read_tier_ledger(client, machines["web"], "web")
                orig_after = _parse_or_none(orig_after_raw)
                result["original_after"] = None if orig_after is None else len(orig_after)
                ok = orig_before is not None and orig_after is not None
                if ok:
                    ok = orig_after[: len(orig_before or [])] == orig_before
                    ok = ok and len(orig_after) > len(orig_before)
                try:
                    status = _client_status(client, machines["client"])
                    orders = status.get("orders", [])
                    ok = ok and orders == list(range(1, len(orders) + 1))
                    ok = ok and len(orders) > len(orig_before or [])
                except Exception as error:
                    errors.append(f"original client status unreadable: {error}")
                    ok = False
                result["original_unaffected"] = bool(ok)
                if not ok:
                    errors.append("original fleet was affected by the fork run")

        if not errors:
            result["status"] = "consistent"

    except Exception as error:
        errors.append(f"{type(error).__name__}: {error}")
    finally:
        for process in processes:
            with contextlib.suppress(Exception):
                process.cancel()
        if client is not None:
            for mid in fork_mids.values():
                _remove_machine(client, mid, args.timeout, cleanup)
            for point in dict.fromkeys(point_ids):
                _remove(client, "point", point, cleanup)
            for mid in machines.values():
                _remove_machine(client, mid, args.timeout, cleanup)
            if network is not None:
                _remove(client, "network", network.id, cleanup)
            for disk in reversed(disks):
                _remove(client, "disk", disk, cleanup)
        if cleanup:
            result["status"] = "failed"
        result["cleanup_ok"] = not cleanup
        result["seconds"] = time.monotonic() - started

    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "consistent" else 1


if __name__ == "__main__":
    raise SystemExit(main())
