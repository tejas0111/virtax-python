#!/usr/bin/env python3
"""Three real virtax guests, acknowledged orders and real coordinated points.

Web, db and cache are separate machines on one real cluster network; a fourth
client machine outside the checkpointed set submits orders continuously. The
host records acknowledged orders externally from the client's status file.
Independent points are taken from the three tier guests at different times; a
fresh stack started from those restored ledger bytes must reject the next
order. Fleet Cut fences web admission, drains to a client-visible busy reply,
stops all three guests, captures three real points and resumes them; the
restored ledgers must agree, contain every pre-cut acknowledgement and accept
and durably apply the next order on all tiers from a fresh stack.

Usage:
    python scripts/live_transaction_fleet.py --api 10.40.14.123 --json transaction-fleet.json
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import virtax_flow
from virtax_flow.bisect import _remove_disk_quietly
from virtax_flow.fleet import fleet_cut
from virtax_flow.fleet_live import _configured, _remove_machine

SERVICE = "virtax-flow"


def _progress_line(elapsed: float, message: str) -> str:
    """Format one optional stderr progress line (keeps stdout pure JSON)."""
    return f"[+{elapsed:6.1f}s] {message}"


TIER_SCRIPT = "/opt/transaction_tier.py"
WORKLOAD = "/opt/transaction_workload.py"
BASE = "/var/lib/virtax-flow-tx"
TIERS = ("web", "db", "cache")
_CONFIG = {"quiesce": [], "resume": [], "hook_timeout_seconds": 4}


def _resolve(tier: str) -> str:
    return f"""found=
for entry in /proc/[0-9]*; do
    other=${{entry#/proc/}}
    [ "$other" = "$$" ] && continue
    cmd=$(tr '\\0' ' ' < "$entry/cmdline" 2>/dev/null) || continue
    case "$cmd" in *transaction_tier.py*--tier*{tier}*) found=$other; break ;; esac
done
[ -n "$found" ] || exit 1
pid=$found
"""


def fence_commands(tier: str, *, drain: bool = True) -> tuple[str, str]:
    wait = ""
    if tier == "web" and drain:
        wait = """touch /run/tx.fence || exit 1
i=0
while [ ! -f /run/tx.refused ] && [ "$i" -lt 100 ]; do i=$((i+1)); sleep 0.02; done
[ -f /run/tx.refused ] || exit 1
"""
    stop = (
        _resolve(tier)
        + wait
        + """kill -STOP "$pid" || exit 1
i=0
while [ "$i" -lt 60 ]; do
    while read -r key state rest; do
        [ "$key" = State: ] || continue
        if [ "$state" = T ]; then exit 0; fi
        break
    done < "/proc/$pid/status" || exit 1
    i=$((i+1)); sleep 0.02
done
exit 1"""
    )
    resume = (
        _resolve(tier)
        + """rm -f /run/tx.fence /run/tx.refused || exit 1
kill -CONT "$pid" || exit 1"""
    )
    return stop, resume


def _source(name: str) -> bytes:
    root = Path(__file__).resolve().parents[1]
    candidate = root / "guest" / name
    if candidate.is_file():
        return candidate.read_bytes()
    return Path(__file__).with_name(name).read_bytes()


def _ip(client, mid: str) -> str:
    code = (
        "lines=open('/proc/net/fib_trie').read().splitlines()\n"
        "out=[]\n"
        "for i,l in enumerate(lines):\n"
        " p=l.strip()\n"
        " if p.startswith('|-- ') and i+1<len(lines) and 'host LOCAL' in lines[i+1]:\n"
        "  ip=p[4:]\n"
        "  if ip and ip[0].isdigit() and not ip.startswith('127.'): out.append(ip)\n"
        "print(' '.join(out))\n"
    )
    result = client.machine.exec(mid, ["python3", "-c", code], timeout=30)
    if not result.ok or not result.text.strip():
        raise RuntimeError(f"{mid}: could not read network address: {result.error_text}")
    return result.text.strip().split()[0]


def _read_tier_ledger(client, mid: str, tier: str) -> str:
    return client.machine.fs.read_text(mid, f"{BASE}/{tier}/ledger")


def _remove(client, kind: str, resource_id: str, cleanup: list[str]) -> None:
    try:
        if kind == "disk":
            _remove_disk_quietly(client, resource_id)
        else:
            getattr(client, kind).remove(resource_id)
    except Exception as error:
        cleanup.append(f"remove {resource_id}: {error}")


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


def _parse_ack_times(text: str) -> dict[int, float]:
    """Parse ack-times.log text: returns {order: timestamp} for lines 'order ts'."""
    result: dict[int, float] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) >= 2:
            try:
                order = int(parts[0])
                ts = float(parts[1])
                result[order] = ts
            except ValueError:
                continue
    return result


def _client_status(client, client_mid: str, timeout: float = 60.0) -> dict[str, Any]:
    deadline = time.monotonic() + max(0.01, timeout)
    while time.monotonic() < deadline:
        try:
            return json.loads(client.machine.fs.read_text(client_mid, f"{BASE}/status.json"))
        except Exception:
            time.sleep(0.05)
    raise TimeoutError("client status not readable")


def _wait_orders(client, client_mid: str, minimum: int, timeout: float) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        try:
            data = json.loads(client.machine.fs.read_text(client_mid, f"{BASE}/status.json"))
        except Exception:
            data = None
        last = data
        if data and len(data.get("orders", [])) >= minimum:
            return data
        time.sleep(0.05)
    raise TimeoutError(f"expected {minimum} acknowledged orders; last={last}")


def _restore_ledger(client, point: str, tier: str, timeout: float, cleanup: list[str]) -> str:
    boot = client.point.get(point).disks["boot"]
    copy = client.disk.copy(boot).id
    fork = None
    try:
        client.disk.ready(copy, strict=True, timeout=timeout)
        fork = client.machine.create(point=point, point_disk=copy, wait=False).id
        client.machine.until(fork, "running", timeout=timeout)
        stop, _ = fence_commands(tier, drain=False)
        stopped = client.machine.exec(fork, ["sh", "-c", stop], timeout=min(timeout, 30.0))
        if not stopped.ok:
            raise RuntimeError(f"could not stop restored {tier}: {stopped.error_text}")
        return _read_tier_ledger(client, fork, tier)
    finally:
        if fork is not None:
            _remove_machine(client, fork, timeout, cleanup)
        _remove(client, "disk", copy, cleanup)


def _fresh_next(
    client,
    ledgers: dict[str, str],
    timeout: float,
    cleanup: list[str],
) -> dict[str, Any]:
    boot = client.disk.from_image("python:3.13-slim")
    fresh = None
    try:
        client.disk.ready(boot.id, strict=True, timeout=timeout)
        fresh = client.machine.create(
            boot.id, name="tx-fresh-stack", args=["sleep", "3600"], wait=False, timeout=timeout
        ).id
        client.machine.until(fresh, "running", timeout=timeout)
        client.machine.fs.write(fresh, WORKLOAD, _source("transaction_workload.py"))
        client.machine.exec(
            fresh,
            ["mkdir", "-p", f"{BASE}/web", f"{BASE}/db", f"{BASE}/cache"],
            timeout=30,
        )
        for tier in TIERS:
            client.machine.fs.write(fresh, f"{BASE}/{tier}/ledger", ledgers.get(tier, ""))
        result = client.machine.exec(
            fresh,
            ["python3", WORKLOAD, "next", "--ports", "next"],
            timeout=min(timeout, 60.0),
        )
        line = result.text.strip().splitlines()[-1] if result.text.strip() else ""
        parsed = json.loads(line)
        parsed["exit_code"] = result.code
        # Read back the files after the fresh processes exit. The workload's
        # JSON contains parsed ID lists, not the on-disk ledger bytes.
        raw = {tier: _read_tier_ledger(client, fresh, tier) for tier in TIERS}
        if parsed.pop("ledgers") != {tier: _parse_or_none(raw[tier]) for tier in TIERS}:
            raise ValueError("fresh stack report disagrees with persisted ledgers")
        return {**parsed, "ledgers": raw}
    finally:
        if fresh is not None:
            _remove_machine(client, fresh, timeout, cleanup)
        _remove(client, "disk", boot.id, cleanup)


def _window(pre_orders: int, pre_busy: int, during: dict[str, Any]) -> dict[str, int | float]:
    """Record cut-window acknowledgments observed between pre-snapshot and post-cut status."""
    acks = max(0, len(during.get("orders", [])) - pre_orders)
    busy = during.get("busy", 0) - pre_busy
    return {
        "cut_window_acks": acks,
        "cut_window_busy": busy,
    }


def _summary(ledgers: dict[str, str]) -> dict[str, Any]:
    parsed = {tier: _parse_or_none(ledgers.get(tier)) for tier in TIERS}
    return {
        "lengths": {tier: (None if parsed[tier] is None else len(parsed[tier])) for tier in TIERS},
        "sha256": {
            tier: hashlib.sha256((ledgers.get(tier) or "").encode()).hexdigest() for tier in TIERS
        },
        "equal": (
            len(set(ledgers.values())) == 1
            and None not in parsed.values()
            and len({tuple(value or []) for value in parsed.values()}) == 1
        ),
        "parsed": parsed,
    }


def _back_to_back(client, machines, point_ids, timeout, cleanup):
    """No restores, order waits or client reads between the three captures."""
    before = _client_status(client, machines["client"])["orders"]
    points = {}
    start = time.monotonic()
    for tier in TIERS:
        point = client.machine.capture(
            machines[tier], name=f"tx3-b2b-{tier}", wait=True, timeout=timeout
        ).id
        point_ids.append(point)
        points[tier] = point
    span = time.monotonic() - start
    after = _client_status(client, machines["client"])["orders"]
    if not before or after[:len(before)] != before or after != list(range(1, len(after) + 1)):
        raise ValueError("client acknowledgments are not a growing contiguous prefix")
    raw = {t: _restore_ledger(client, points[t], t, timeout, cleanup) for t in TIERS}
    summary = _summary(raw)
    parsed = summary["parsed"]
    if not all(parsed.values()):
        raise ValueError("empty or malformed back-to-back ledger")
    common = set.intersection(*(set(parsed[t]) for t in TIERS))
    window = set(after[len(before):])
    next_write = _fresh_next(client, raw, timeout, cleanup)
    next_write["unchanged"] = next_write.pop("ledgers") == raw
    return {
        "mode": "back_to_back", "points": points, "capture_span_ms": round(span * 1000, 3),
        "pre_capture_acks": len(before), "end_capture_acks": len(after),
        "pre_ack_missing_any": len(set(before) - common), "capture_window_acks": len(window),
        "capture_window_missing_from_earliest": len(window.difference(parsed["web"])),
        "capture_window_missing_from_any": len(window - common),
        "ledger_divergent": not summary["equal"], "lengths": summary["lengths"],
        "end_ids": {t: parsed[t][-1] for t in TIERS}, "sha256": summary["sha256"],
        "next": next_write,
    }


def _reproduced_control(row):
    """Distinguish a repeat of the recorded three-way split from other outcomes."""
    web, db, cache = (row["lengths"][tier] for tier in TIERS)
    return (
        row["pre_capture_acks"] <= web < db < cache <= row["end_capture_acks"]
        and row["pre_ack_missing_any"] == 0
        and row["capture_span_ms"] > 0
        and row["next"] == {
            "order": web + 1, "result": "rejected", "reply": f"out-of-sequence {web + 1}",
            "exit_code": 3, "unchanged": True,
        }
    )


def run(client, *, timeout: float = 480.0, progress: bool = False) -> dict[str, Any]:
    started = time.monotonic()

    def note(message: str) -> None:
        if progress:
            print(_progress_line(time.monotonic() - started, message), file=sys.stderr, flush=True)

    build = ""
    with contextlib.suppress(Exception):
        build = str(client.cluster.version().build)
    result: dict[str, Any] = {
        "status": "failed",
        "backend": {
            "build": build,
            "simulated": build == "virtax-fake",
            "endpoint": client.endpoint.target,
        },
        "machines": {},
        "independent": {"points": {}, "missing_acknowledged": [], "torn": False, "next": None},
        "fleet": {
            "cut_id": None,
            "points": {},
            "pre_orders": 0,
            "post_orders": 0,
            "restored_covers_pre": False,
            "prefix_of_post": False,
            "next": None,
            "consistent": False,
        },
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
    try:
        if result["backend"]["simulated"] or not build:
            raise ValueError("live_transaction_fleet requires a real cluster build")
        note(f"connected: real cluster build {build}")
        if not any(s.name == SERVICE for s in client.guest_service.list()):
            result.update(
                status="unavailable",
                note=f"Guest service {SERVICE} is not registered",
                cleanup_ok=True,
                seconds=time.monotonic() - started,
            )
            return result
        network = client.network.create(name="tx3-net")
        result["network"] = network.id
        note(f"network {network.id} created")
        configs = {tier: fence_commands(tier) for tier in TIERS}
        for name in (*TIERS, "client"):
            boot = client.disk.from_image("python:3.13-slim")
            disks.append(boot.id)
            client.disk.ready(boot.id, timeout=timeout, strict=True)
            kwargs: dict[str, Any] = {}
            if name != "client":
                stop, resume = configs[name]
                kwargs["services"] = [(SERVICE, {**_CONFIG, "quiesce": [stop], "resume": [resume]})]
            machine = client.machine.create(
                boot.id,
                name=f"tx3-{name}",
                args=["sleep", "3600"],
                devices=[client.machine.device.net("eth0", network.id)],
                wait=False,
                timeout=timeout,
                **kwargs,
            )
            machines[name] = machine.id
            result["machines"][name] = machine.id
        for name in (*TIERS, "client"):
            client.machine.until(machines[name], "running", timeout=timeout)
        note("four guests running (web, db, cache, client)")
        addresses = {tier: _ip(client, machines[tier]) for tier in TIERS}
        result["addresses"] = addresses
        for tier in TIERS:
            stop, resume = configs[tier]
            _configured(
                client,
                machines[tier],
                SERVICE,
                timeout,
                {**_CONFIG, "quiesce": [stop], "resume": [resume]},
            )
            client.machine.fs.write(machines[tier], TIER_SCRIPT, _source("transaction_tier.py"))
            args = ["python3", TIER_SCRIPT, "tier", "--tier", tier]
            if tier == "web":
                args += ["--db", addresses["db"], "--cache", addresses["cache"]]
            process = client.machine.spawn(machines[tier], args, keep=True)
            processes.append(process)
            process.end()
            deadline = time.monotonic() + timeout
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
        state = _wait_orders(client, machines["client"], 3, timeout)
        note("tier services ready; external client is acknowledging orders")

        fast = _back_to_back(client, machines, point_ids, timeout, cleanup)
        note(
            "independent back-to-back points: ledgers "
            f"{fast['lengths']}, next order {fast['next']['order']} {fast['next']['result']}, "
            f"{fast['capture_window_missing_from_earliest']} of {fast['capture_window_acks']} "
            "capture-window acks missing"
        )
        result["back_to_back"] = fast
        if not _reproduced_control(fast):
            errors.append("back-to-back control did not reproduce the recorded split and rejection")

        # Independent captures of the three tier guests at spaced moments.
        ind = result["independent"]
        ind["boundary_orders"] = {}
        ledgers_raw = {}
        for tier in TIERS:
            before = _client_status(client, machines["client"])["orders"]
            ind["boundary_orders"][tier] = len(before)
            captured = client.machine.capture(
                machines[tier], name=f"tx3-ind-{tier}", wait=True, timeout=timeout
            )
            point = captured.id
            point_ids.append(point)
            ind["points"][tier] = point
            raw = _restore_ledger(client, point, tier, timeout, cleanup)
            parsed = _parse_or_none(raw)
            if not parsed:
                raise ValueError(f"independent {tier} ledger unreadable")
            ind[f"ledger_{tier}"] = [len(parsed), parsed[0], parsed[-1]]
            state = _wait_orders(client, machines["client"], len(parsed) + 2, timeout)
            ind[f"ledger_{tier}_sha256"] = hashlib.sha256(raw.encode()).hexdigest()
            ledgers_raw[tier] = raw
        parsed_ind = {tier: _parse_or_none(ledgers_raw[tier]) for tier in TIERS}
        ind["torn"] = (
            parsed_ind["web"] != parsed_ind["db"] or parsed_ind["db"] != parsed_ind["cache"]
        )
        # Only count orders already acknowledged BEFORE the last capture.
        common = set.intersection(*(set(values or []) for values in parsed_ind.values()))
        missing = [order for order in before if order not in common]
        ind["missing_acknowledged"] = missing[:20]
        ind["missing_count"] = len(missing)
        ind["missing_range"] = [missing[0], missing[-1]] if missing else []
        rejected = _fresh_next(client, ledgers_raw, timeout, cleanup)
        unchanged = rejected.pop("ledgers") == ledgers_raw
        ind["next"] = {**rejected, "unchanged": unchanged}
        if not ind["torn"] or not missing:
            errors.append("independent captures did not tear acknowledged orders")
        note(
            f"independent staggered points: torn={ind['torn']} missing={ind['missing_count']} "
            f"next order rejected={rejected.get('result') == 'rejected'}"
        )
        order = len(parsed_ind["web"] or []) + 1
        if (
            rejected.get("result") != "rejected"
            or rejected.get("exit_code") != 3
            or rejected.get("reply") != f"out-of-sequence {order}"
            or not unchanged
        ):
            errors.append("fresh independent stack did not cleanly reject the next order")

        # Coordinated Fleet Cut across the three real tier guests.
        control_errors = len(errors)
        pre = _wait_orders(client, machines["client"], len(state["orders"]) + 1, timeout)
        note(f"Fleet Cut starting: {len(pre['orders'])} acknowledged orders before the cut")
        cut_window_start = time.monotonic()
        cut_started_wall = time.time()
        cut = fleet_cut(
            client, [machines[tier] for tier in TIERS], service=SERVICE, timeout=timeout
        )
        # Track all non-removed points before any later step can raise.
        point_ids.extend(pid for pid in cut.points.values() if pid not in cut.removed)
        cut_returned_wall = time.time()
        fleet = result["fleet"]
        fleet["cut_id"] = cut.cut_id
        fleet["status"] = cut.status
        fleet["quiesce_commands_executed"] = cut.quiesce_commands_executed
        pre_orders = pre["orders"]
        fleet["pre_orders"] = len(pre_orders)
        if cut.status != "consistent":
            errors.append(f"Fleet Cut: {cut.status}")
            errors.extend(cut.errors)
            cleanup.extend(cut.cleanup_errors)
        try:
            during = _client_status(client, machines["client"], min(timeout, 60.0))
        except Exception as error:
            errors.append(f"client status after Fleet Cut: {error}")
            during = {"orders": list(pre_orders), "busy": pre.get("busy", 0)}
        window = _window(len(pre["orders"]), pre.get("busy", 0), during)
        fleet.update(window)
        fleet["cut_window_seconds"] = time.monotonic() - cut_window_start
        note(
            f"Fleet Cut returned: status={cut.status} window={fleet['cut_window_seconds']:.3f}s "
            f"acks={fleet['cut_window_acks']} busy={fleet['cut_window_busy']}"
        )

        # Per-acknowledgment timestamps for cut-window measurement
        ack_log_path = f"{BASE}/ack-times.log"
        try:
            ack_text = client.machine.fs.read_text(machines["client"], ack_log_path)
            ack_times = _parse_ack_times(ack_text)
            window_orders = during["orders"][len(pre_orders):]
            cut_window_ack_times = sorted(
                [[order, round(ack_times.get(order, 0.0), 3)] for order in window_orders],
                key=lambda x: x[0],
            )
            cut_returned_after_seconds = round(cut_returned_wall - cut_started_wall, 3)
        except Exception:
            # Log missing/unreadable rather than crash
            cut_window_ack_times = [["log_missing", 0.0]]
            cut_returned_after_seconds = round(cut_returned_wall - cut_started_wall, 3)
        fleet["cut_window_ack_times"] = cut_window_ack_times
        fleet["cut_returned_after_seconds"] = cut_returned_after_seconds
        if cut.status == "consistent":
            fleet_raw: dict[str, str] = {}
            for tier in TIERS:
                point = cut.points[machines[tier]]
                fleet["points"][tier] = point
                fleet_raw[tier] = _restore_ledger(client, point, tier, timeout, cleanup)
            summary = _summary(fleet_raw)
            restored = summary.pop("parsed")["web"]
            fleet["restored"] = summary
            note(f"restored ledgers: {summary['lengths']} equal={summary['equal']}")
            window_orders = during["orders"][len(pre_orders):]
            fleet["cut_window_acks_in_restored"] = sum(
                1 for order in window_orders if order <= len(restored)
            )
            if not summary["equal"]:
                errors.append(f"fleet restored ledgers disagree: {summary['lengths']}")
            else:
                assert restored is not None
                fleet["restored_covers_pre"] = set(pre_orders).issubset(restored)
                if not fleet["restored_covers_pre"]:
                    errors.append("fleet restore lost a pre-cut acknowledged order")
                post = _wait_orders(client, machines["client"], len(restored) + 2, timeout)
                post_orders = post["orders"]
                fleet["post_orders"] = len(post_orders)
                fleet["busy_replies"] = post["busy"] - pre["busy"]
                if not cut.quiesce_commands_executed or fleet["busy_replies"] <= 0:
                    errors.append("missing hook or client fence evidence")
                fleet["prefix_of_post"] = post_orders[: len(restored)] == restored
                if not fleet["prefix_of_post"]:
                    errors.append("fleet restore is not a prefix of post-resume orders")
                next_result = _fresh_next(client, fleet_raw, timeout, cleanup)
                next_summary = _summary(next_result.pop("ledgers"))
                persisted = next_summary.pop("parsed")
                fleet["next"] = {**next_result, **next_summary}
                expected_order = len(restored) + 1
                note(
                    f"fresh fleet stack: order {expected_order} {next_result.get('result')} "
                    f"(exit {next_result.get('exit_code')})"
                )
                if (
                    next_result.get("result") != "accepted"
                    or next_result.get("exit_code") != 0
                    or next_result.get("order") != expected_order
                    or any(persisted[tier] != [*restored, expected_order] for tier in TIERS)
                ):
                    errors.append(f"fresh fleet stack failed to apply order {expected_order}")
                elif len(errors) == control_errors:
                    fleet["consistent"] = True
        if not errors:
            result["status"] = "consistent"
    except Exception as error:
        errors.append(f"{type(error).__name__}: {error}")
    finally:
        for process in processes:
            with contextlib.suppress(Exception):
                process.cancel()
        for point in dict.fromkeys(point_ids):
            _remove(client, "point", point, cleanup)
        for mid in machines.values():
            _remove_machine(client, mid, timeout, cleanup)
        if network is not None:
            _remove(client, "network", network.id, cleanup)
        for disk in disks:
            _remove(client, "disk", disk, cleanup)
        if cleanup:
            result["status"] = "failed"
        result["cleanup_ok"] = not cleanup
        result["seconds"] = time.monotonic() - started
        note(f"complete: status={result['status']} cleanup_ok={result['cleanup_ok']}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default=os.getenv("VIRTAX_API"))
    parser.add_argument("--api-key", default=os.getenv("VIRTAX_API_KEY"))
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--timeout", type=float, default=480.0)
    parser.add_argument(
        "--progress",
        action="store_true",
        help="print timestamped stage lines to stderr (stdout stays pure JSON)",
    )
    args = parser.parse_args()
    if not args.api:
        parser.error("--api or VIRTAX_API is required")
    with virtax_flow.connect(args.api, args.api_key, timeout=args.timeout) as client:
        result = run(client, timeout=args.timeout, progress=args.progress)
    if args.json is not None:
        args.json.write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "status": result["status"],
                "seconds": round(result["seconds"], 2),
                "independent_torn": result["independent"]["torn"],
                "independent_missing": result["independent"].get("missing_count"),
                "independent_next": (result["independent"].get("next") or {}).get("result"),
                "fleet_consistent": result["fleet"]["consistent"],
                "fleet_restored": result["fleet"].get("restored", {}).get("lengths"),
                "fleet_next": (result["fleet"].get("next") or {}).get("reply"),
                "cleanup_ok": result["cleanup_ok"],
                "errors": result["errors"],
                "cleanup_errors": result["cleanup_errors"],
            },
            indent=2,
        )
    )
    return 0 if result["status"] in ("consistent", "unavailable") else 1


if __name__ == "__main__":
    raise SystemExit(main())
