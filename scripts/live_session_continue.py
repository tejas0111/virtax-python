#!/usr/bin/env python3
"""Prove an established TCP connection survives a real fork restore.

One real guest runs web/db/cache tiers over loopback TCP plus a persistent
client that opens a single TCP connection, sends orders and appends every
acknowledgement to a synced log.  A real Fleet Cut through the guest service
pauses the four processes, captures a real memory point and resumes them.
The point is restored into a real fork: its processes are confirmed stopped,
the fork's guest service owns the cut, and Resume wakes those same processes.
The restored fork's client then continues on the *same* TCP connection (same
local port, contiguous acknowledgements, no reconnect/error) and all three
fork ledgers advance and stay equal, while the original machine keeps serving.

Usage:
    python scripts/live_session_continue.py --api 10.40.14.123 --json session-continue-live.json
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

import virtax_flow
from virtax_flow.bisect import _remove_disk_quietly
from virtax_flow.fleet import fleet_cut
from virtax_flow.fleet_live import _configured, _remove_machine

SERVICE = "virtax-flow"
TIERS = ("web", "db", "cache")
BASE = Path("/var/lib/virtax-flow-tx")
TIER_SCRIPT = "/opt/transaction_tier.py"
CLIENT_LOG = f"{BASE}/client.log"
_CONFIG = {"quiesce": [], "resume": [], "hook_timeout_seconds": 4}
_RESOLVE = """w=; d=; c=; cl=
for entry in /proc/[0-9]*; do
    other=${entry#/proc/}
    [ "$other" = "$$" ] && continue
    cmd=$(tr '\\0' ' ' < "$entry/cmdline" 2>/dev/null) || continue
    case "$cmd" in
        *transaction_tier.py*--tier*web*) w=$other ;;
        *transaction_tier.py*--tier*db*) d=$other ;;
        *transaction_tier.py*--tier*cache*) c=$other ;;
        *transaction_tier.py*client-persistent*) cl=$other ;;
    esac
done
[ -n "$w" ] && [ -n "$d" ] && [ -n "$c" ] && [ -n "$cl" ] || exit 1
"""
_STATES = (
    _RESOLVE
    + """for p in "$w" "$d" "$c" "$cl"; do
    awk '/^State:/ {print $2}' "/proc/$p/status" 2>/dev/null || echo missing
done"""
)


def fence_commands() -> tuple[str, str]:
    stop = (
        _RESOLVE
        + """touch /run/tx.fence || exit 1
i=0
while [ ! -f /run/tx.refused ] && [ "$i" -lt 150 ]; do i=$((i+1)); sleep 0.02; done
[ -f /run/tx.refused ] || exit 1
kill -STOP "$w" "$d" "$c" "$cl" || exit 1
i=0
while [ "$i" -lt 120 ]; do
    ok=1
    for p in "$w" "$d" "$c" "$cl"; do
        state=$(awk '/^State:/ {print $2}' "/proc/$p/status" 2>/dev/null)
        [ "$state" = T ] || ok=0
    done
    [ "$ok" = 1 ] && exit 0
    i=$((i+1)); sleep 0.02
done
exit 1"""
    )
    resume = (
        _RESOLVE
        + """rm -f /run/tx.fence /run/tx.refused || exit 1
kill -CONT "$w" "$d" "$c" "$cl" || exit 1"""
    )
    return stop, resume


def _source() -> bytes:
    root = Path(__file__).resolve().parents[1]
    candidate = root / "guest/transaction_tier.py"
    if candidate.is_file():
        return candidate.read_bytes()
    return Path(__file__).with_name("transaction_tier.py").read_bytes()


def _parse_ledger(text: str) -> list[int] | None:
    if text and not text.endswith("\n"):
        return None
    try:
        values = [int(line) for line in text.splitlines()]
    except ValueError:
        return None
    if values != list(range(1, len(values) + 1)):
        return None
    return values


def _complete(text: str) -> str:
    end = text.rfind("\n")
    return text[: end + 1] if end >= 0 else ""


def _parse_client(text: str) -> dict[str, Any] | None:
    complete = _complete(text)
    lines = complete.splitlines()
    if not lines or not lines[0].startswith("connected local_port="):
        return None
    try:
        local_port = int(lines[0].split("=", 1)[1])
    except ValueError:
        return None
    acks: list[int] = []
    errors: list[str] = []
    for line in lines[1:]:
        if line.startswith("ack "):
            try:
                acks.append(int(line[4:]))
            except ValueError:
                errors.append(line)
        elif line.startswith("error "):
            errors.append(line)
    return {
        "local_port": local_port,
        "acks": len(acks),
        "contiguous": acks == list(range(1, len(acks) + 1)),
        "errors": errors,
        "sha256": hashlib.sha256(complete.encode()).hexdigest(),
    }


def _read_state(client, mid: str) -> dict[str, Any]:
    result = client.machine.exec(mid, ["sh", "-c", _STATES], timeout=30)
    states = result.text.strip().splitlines()
    return {"ok": result.ok, "states": states, "all_stopped": states == ["T"] * 4}


def _read_machine(client, mid: str) -> tuple[dict[str, Any], dict[str, str], dict[str, list[int]]]:
    raw = {tier: client.machine.fs.read_text(mid, f"{BASE}/{tier}/ledger") for tier in TIERS}
    parsed = {tier: _parse_ledger(raw[tier]) for tier in TIERS}
    log_text = client.machine.fs.read_text(mid, CLIENT_LOG)
    info = _parse_client(log_text)
    if info is None:
        raise ValueError("client log unreadable")
    return info, raw, parsed


def _wait_consistent(
    client, mid: str, minimum_acks: int, timeout: float
) -> tuple[dict[str, Any], dict[str, str], dict[str, list[int]]]:
    deadline = time.monotonic() + timeout
    last: Any = "unreadable"
    while time.monotonic() < deadline:
        try:
            info, raw, parsed = _read_machine(client, mid)
            last = (info["acks"], {t: None if p is None else len(p) for t, p in parsed.items()})
            if info["errors"]:
                raise RuntimeError(f"client error: {info['errors'][0]}")
            lengths = {t: None if parsed[t] is None else len(parsed[t]) for t in TIERS}
            if (
                info["acks"] >= minimum_acks
                and info["contiguous"]
                and all(parsed[t] is not None for t in TIERS)
                and len(set(raw.values())) == 1
                and all(lengths[t] == info["acks"] for t in TIERS)
            ):
                return info, raw, parsed
        except RuntimeError:
            raise
        except Exception as error:
            last = f"{type(error).__name__}: {error}"
        time.sleep(0.05)
    raise TimeoutError(f"consistent state with >= {minimum_acks} acks not reached: {last}")


def _summary(
    raw: dict[str, str], info: dict[str, Any], parsed: dict[str, list[int]]
) -> dict[str, Any]:
    return {
        "lengths": {t: (None if parsed[t] is None else len(parsed[t])) for t in TIERS},
        "equal": (
            len(set(raw.values())) == 1
            and all(parsed[t] is not None for t in TIERS)
            and len({tuple(parsed[t] or []) for t in TIERS}) == 1
        ),
        "sha256": {t: hashlib.sha256(raw[t].encode()).hexdigest() for t in TIERS},
        "client_acks": info["acks"],
        "local_port": info["local_port"],
        "acks_contiguous": info["contiguous"],
        "client_errors": info["errors"],
        "client_sha256": info["sha256"],
    }


def _remove(client, kind: str, resource_id: str, cleanup: list[str]) -> None:
    try:
        if kind == "disk":
            _remove_disk_quietly(client, resource_id)
        else:
            getattr(client, kind).remove(resource_id)
    except Exception as error:
        cleanup.append(f"remove {resource_id}: {error}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default=os.getenv("VIRTAX_API"))
    parser.add_argument("--api-key", default=os.getenv("VIRTAX_API_KEY"))
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=240.0)
    args = parser.parse_args()
    if not args.api:
        parser.error("--api or VIRTAX_API is required")

    started = time.monotonic()
    build = ""
    client = None
    result: dict[str, Any] = {
        "status": "failed",
        "build": "",
        "simulated": False,
        "endpoint": "",
        "machine": None,
        "cut_id": None,
        "point": None,
        "fork_id": None,
        "restored": None,
        "hooks_before_resume_ok": False,
        "stopped_before_resume": False,
        "resume_reply": None,
        "running_after_resume": False,
        "final": None,
        "session_continued": False,
        "original": None,
        "errors": [],
        "cleanup_errors": [],
        "cleanup_ok": False,
        "seconds": 0.0,
    }
    errors = result["errors"]
    cleanup = result["cleanup_errors"]
    disk = None
    mid = None
    fork = None
    point_ids: list[str] = []
    copy_ids: list[str] = []
    processes: list[Any] = []

    try:
        client = virtax_flow.connect(args.api, args.api_key, timeout=args.timeout)
        build = str(client.cluster.version().build)
        result.update(
            build=build, simulated=build == "virtax-fake", endpoint=client.endpoint.target
        )
        if result["simulated"] or not build:
            raise ValueError("live_session_continue requires a real cluster build")
        if not any(s.name == SERVICE for s in client.guest_service.list()):
            result.update(
                status="unavailable",
                note=f"Guest service {SERVICE} is not registered",
                cleanup_ok=True,
                seconds=time.monotonic() - started,
            )
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps(result, indent=2) + "\n")
            print(json.dumps(result, indent=2))
            return 0

        stop, resume = fence_commands()
        config = {**_CONFIG, "quiesce": [stop], "resume": [resume]}
        disk = client.disk.from_image("python:3.13-slim")
        client.disk.ready(disk.id, timeout=args.timeout, strict=True)
        mid = client.machine.create(
            disk.id,
            name="tx-session",
            args=["sleep", "3600"],
            services=[(SERVICE, config)],
            wait=False,
            timeout=args.timeout,
        ).id
        result["machine"] = mid
        client.machine.until(mid, "running", timeout=args.timeout)
        _configured(client, mid, SERVICE, args.timeout, config)

        client.machine.fs.write(mid, TIER_SCRIPT, _source())
        ports = {"web": 18201, "db": 18202, "cache": 18203}
        for tier in TIERS:
            tier_args = [
                "python3",
                TIER_SCRIPT,
                "tier",
                "--tier",
                tier,
                "--port",
                str(ports[tier]),
            ]
            if tier == "web":
                tier_args += [
                    "--db",
                    "127.0.0.1",
                    "--db-port",
                    str(ports["db"]),
                    "--cache",
                    "127.0.0.1",
                    "--cache-port",
                    str(ports["cache"]),
                ]
            process = client.machine.spawn(mid, tier_args, keep=True)
            processes.append(process)
            process.end()
        for tier in TIERS:
            deadline = time.monotonic() + args.timeout
            while time.monotonic() < deadline:
                try:
                    client.machine.fs.read_text(mid, f"{BASE}/ready-{ports[tier]}")
                    break
                except Exception:
                    time.sleep(0.05)
            else:
                raise TimeoutError(f"{tier} did not become ready")
        process = client.machine.spawn(
            mid,
            [
                "python3",
                TIER_SCRIPT,
                "client-persistent",
                "--web",
                "127.0.0.1",
                "--port",
                "18201",
                "--out",
                CLIENT_LOG,
            ],
            keep=True,
        )
        processes.append(process)
        process.end()

        _wait_consistent(client, mid, 150, args.timeout)
        cut = fleet_cut(client, [mid], service=SERVICE, timeout=args.timeout)
        point_ids.extend(pid for pid in cut.points.values() if pid not in cut.removed)
        result["cut_id"] = cut.cut_id
        if cut.status != "consistent" or not cut.quiesce_commands_executed:
            errors.append(f"Fleet Cut: status={cut.status}")
            errors.extend(cut.errors)
            cleanup.extend(cut.cleanup_errors)
        else:
            point = cut.points[mid]
            result["point"] = point

            boot_disk = client.point.get(point).disks["boot"]
            copy = client.disk.copy(boot_disk).id
            copy_ids.append(copy)
            client.disk.ready(copy, strict=True, timeout=args.timeout)
            fork = client.machine.create(
                point=point, point_disk=copy, wait=False, timeout=args.timeout
            ).id
            result["fork_id"] = fork
            client.machine.until(fork, "running", timeout=args.timeout)

            hooks = json.loads(
                client.machine.call(fork, SERVICE, "/virtax.flow.State/Hooks", timeout=args.timeout)
            )
            result["hooks_before_resume_ok"] = (
                hooks.get("cut") == cut.cut_id and hooks.get("quiesced") is True
            )
            if not result["hooks_before_resume_ok"]:
                errors.append(f"fork Hooks mismatch: cut={hooks.get('cut')}")
            state = _read_state(client, fork)
            result["stopped_before_resume"] = bool(state["ok"] and state["all_stopped"])
            if not result["stopped_before_resume"]:
                errors.append(f"fork processes not all stopped: {state['states']}")

            rest_info, rest_raw, rest_parsed = _wait_consistent(
                client, fork, 50, min(args.timeout, 30)
            )
            result["restored"] = _summary(rest_raw, rest_info, rest_parsed)
            rest_len = result["restored"]["lengths"]["web"]
            rest_acks = rest_info["acks"]

            reply = json.loads(
                client.machine.call(
                    fork,
                    SERVICE,
                    "/virtax.flow.State/Resume",
                    json.dumps({"cut": cut.cut_id}).encode(),
                    timeout=args.timeout,
                )
            )
            result["resume_reply"] = reply
            if not isinstance(reply, dict) or reply.get("ok") is not True:
                raise ValueError(f"fork Resume refused: {reply}")

            deadline = time.monotonic() + 10
            running = False
            while time.monotonic() < deadline:
                state_after = _read_state(client, fork)
                if state_after["ok"] and "T" not in state_after["states"]:
                    running = True
                    break
                time.sleep(0.05)
            result["running_after_resume"] = running
            if not running:
                errors.append("fork processes did not leave stopped state after Resume")

            fin_info, fin_raw, fin_parsed = _wait_consistent(
                client, fork, rest_acks + 3, args.timeout
            )
            result["final"] = _summary(fin_raw, fin_info, fin_parsed)
            final_lengths = result["final"]["lengths"]
            final_ok = (
                result["final"]["equal"]
                and result["final"]["acks_contiguous"]
                and result["final"]["client_errors"] == []
                and fin_info["local_port"] == rest_info["local_port"]
                and fin_info["acks"] > rest_acks
                and all(final_lengths[t] > rest_len for t in TIERS)
                and result["final"]["sha256"]["web"] != result["restored"]["sha256"]["web"]
            )
            result["session_continued"] = bool(final_ok)
            if not final_ok:
                errors.append(
                    f"session did not continue cleanly: restored={result['restored']} "
                    f"final={result['final']}"
                )

            # Original machine must still be serving its own client.
            orig_info_after, orig_raw_after, orig_parsed_after = _wait_consistent(
                client, mid, rest_acks + 10, args.timeout
            )
            # The original ran ahead during fork work; compare with the restored
            # point's acknowledgement count as the lower bound.
            orig_summary = _summary(orig_raw_after, orig_info_after, orig_parsed_after)
            orig_ok = (
                orig_summary["equal"]
                and orig_summary["acks_contiguous"]
                and orig_summary["client_errors"] == []
                and orig_summary["client_acks"] > rest_acks
                and all(orig_summary["lengths"][t] > rest_len for t in TIERS)
            )
            result["original"] = orig_summary
            if not orig_ok:
                errors.append("original machine did not keep serving after the cut")

        if not errors:
            result["status"] = "consistent"
    except Exception as error:
        errors.append(f"{type(error).__name__}: {error}")
    finally:
        for process in processes:
            with contextlib.suppress(Exception):
                process.cancel()
        if client is not None:
            if fork is not None:
                _remove_machine(client, fork, args.timeout, cleanup)
            for point in dict.fromkeys(point_ids):
                _remove(client, "point", point, cleanup)
            for copy_id in dict.fromkeys(copy_ids):
                _remove(client, "disk", copy_id, cleanup)
            if mid is not None:
                _remove_machine(client, mid, args.timeout, cleanup)
            if disk is not None:
                _remove(client, "disk", disk.id, cleanup)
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
