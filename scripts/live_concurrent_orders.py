#!/usr/bin/env python3
"""Real-cluster concurrent SQLite order workload with Fleet Cut.

Two data guests (web holds SQLite web + cache tables; db holds SQLite db) run
eight concurrent TCP clients. Every acknowledged order commits to db, web and
cache; a web-side fence + active-request drain runs before the guest stops.
Independent points spaced across the capture window restore different SQLite
prefixes; Fleet Cut restores identical sets across all three SQLite files and
a fresh server accepts a further concurrent batch on every tier.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import virtax_flow
from virtax_flow.fleet import fleet_cut
from virtax_flow.fleet_live import _remove_machine

SERVICE = "virtax-flow"
BASE = "/var/lib/virtax-flow-concurrent"
GUEST = "/opt/concurrent_orders.py"
SOURCE = Path(__file__).resolve().parents[1] / "guest" / "concurrent_orders.py"
WEB_PORT = 18500
DB_PORT = 18502
FRESH_COUNT = 64
FAIR_TRIALS = 5


def _progress(phase: str, **metrics: Any) -> None:
    stamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    print(stamp, phase, json.dumps(metrics), file=sys.stderr, flush=True)


def _capture_progress(phase: str, capture: dict[str, Any]) -> None:
    _progress(phase, **{key: capture[key] for key in (
        "counts", "equal", "pre_acked", "window_acks", "window_missing_from_web",
        "window_missing_from_db",
    )})


def _communicate_script(role: str) -> str:
    pattern = f'*"concurrent_orders.py {role}"*'
    resolve = f"""found=
for entry in /proc/[0-9]*; do
    other=${{entry#/proc/}}
    [ "$other" = "$$" ] && continue
    cmd=$(tr '\\0' ' ' < "$entry/cmdline" 2>/dev/null) || continue
    case "$cmd" in {pattern}) found=$other; break ;; esac
done
[ -n "$found" ] || exit 1
pid=$found
"""
    return resolve


def _web_stop() -> str:
    return _communicate_script("web") + """touch /run/cx.fence || exit 1
i=0
while [ "$i" -lt 700 ]; do
    if [ -f /run/cx.drained ] && [ -f /run/cx.refused ]; then break; fi
    i=$((i+1)); sleep 0.02
done
[ -f /run/cx.drained ] || exit 1
[ -f /run/cx.refused ] || exit 1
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


def _web_cont() -> str:
    return _communicate_script("web") + """rm -f /run/cx.fence /run/cx.refused /run/cx.drained || exit 1
kill -CONT "$pid" || exit 1"""


def _db_stop() -> str:
    return _communicate_script("db") + """kill -STOP "$pid" || exit 1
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


def _db_cont() -> str:
    return _communicate_script("db") + 'kill -CONT "$pid" || exit 1'


def _ip(client: Any, mid: str) -> str:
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


def _remove(client: Any, kind: str, resource_id: str, cleanup: list[str]) -> None:
    try:
        getattr(client, kind).remove(resource_id)
    except Exception as error:
        if getattr(error, "code", None) not in (
            "no-such-disk", "no-such-point", "no-such-network", "no-such-machine", "already-stopped"
        ):
            cleanup.append(f"remove {kind} {resource_id}: {error}")


def _wait_file(client: Any, mid: str, path: str, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            client.machine.fs.read_text(mid, path)
            return
        except Exception:
            time.sleep(0.05)
    raise TimeoutError(f"{mid}: {path} did not appear")


def _acks(client: Any, client_mid: str) -> dict[str, float]:
    text = client.machine.fs.read_text(client_mid, f"{BASE}/acks.log")
    result: dict[str, float] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2:
            result[parts[0]] = float(parts[1])
    return result


def _wait_acks(client: Any, client_mid: str, minimum: int, timeout: float) -> dict[str, float]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            acked = _acks(client, client_mid)
        except Exception:
            acked = {}
        if len(acked) >= minimum:
            return acked
        time.sleep(0.05)
    raise TimeoutError(f"client acked only {len(acked)} < {minimum}")


def _wait_growth(
    client: Any, client_mid: str, before: int, delta: int, timeout: float
) -> dict[str, float]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        acked = _acks(client, client_mid)
        if len(acked) >= before + delta:
            return acked
        time.sleep(0.02)
    raise TimeoutError(f"client acked only {len(acked)} < {before + delta}")


def _exec_json(client: Any, mid: str, args: list[str], timeout: float) -> dict[str, Any]:
    result = client.machine.exec(mid, args, timeout=timeout)
    if not result.ok:
        raise RuntimeError(f"{mid} {' '.join(args)}: {result.error_text or result.text}")
    line = result.text.strip().splitlines()[-1]
    return json.loads(line)


def _dump(client: Any, mid: str, timeout: float) -> dict[str, Any]:
    return _exec_json(
        client, mid, ["python3", GUEST, "dump", "--workdir", BASE], min(timeout, 90.0)
    )


def _read_status(client: Any, mid: str, name: str) -> dict[str, Any]:
    with contextlib.suppress(Exception):
        data = json.loads(client.machine.fs.read_text(mid, f"{BASE}/{name}"))
        if isinstance(data, dict):
            return data
    return {}


def _stop_fork_workload(client: Any, mid: str, timeout: float, *, kill: bool = False) -> None:
    signal = "KILL" if kill else "STOP"
    code = (
        "for entry in /proc/[0-9]*; do "
        "other=${entry#/proc/}; [ \"$other\" = \"$$\" ] && continue; "
        "cmd=$(tr '\\0' ' ' < \"$entry/cmdline\" 2>/dev/null) || continue; "
        "case \"$cmd\" in *\"concurrent_orders.py\"*) "
        f"kill -{signal} \"$other\" 2>/dev/null || true;; esac; "
        "done; true"
    )
    client.machine.exec(mid, ["sh", "-c", code], timeout=min(timeout, 30.0))


def _fork(
    client: Any, point: str, timeout: float, machines: list[str], disks: list[str]
) -> str:
    boot = client.point.get(point).disks["boot"]
    copy = client.disk.copy(boot).id
    disks.append(copy)
    client.disk.ready(copy, strict=True, timeout=timeout)
    mid = client.machine.create(point=point, point_disk=copy, wait=False, timeout=timeout).id
    machines.append(mid)
    client.machine.until(mid, "running", timeout=timeout)
    return mid


def run(client: Any, *, timeout: float = 480.0) -> dict[str, Any]:
    started = time.monotonic()
    _progress("start", timeout=timeout, fair_trials=FAIR_TRIALS)
    build = ""
    with contextlib.suppress(Exception):
        build = str(client.cluster.version().build)
    result: dict[str, Any] = {
        "status": "failed",
        "backend": {"build": build, "simulated": build == "virtax-fake", "endpoint": client.endpoint.target},
        "thresholds": {"fresh_count": FRESH_COUNT, "threads": 8, "fair_trials": FAIR_TRIALS},
        "independent": {},
        "fair": {"trials": []},
        "fleet": {},
        "errors": [],
        "cleanup_errors": [],
        "cleanup_ok": False,
        "seconds": 0.0,
    }
    errors = result["errors"]
    cleanup = result["cleanup_errors"]
    network = None
    machines: dict[str, str] = {}
    all_machine_ids: list[str] = []
    disks: list[str] = []
    points: list[str] = []
    processes: list[Any] = []

    try:
        if not build or build == "virtax-fake":
            raise ValueError("live_concurrent_orders requires a real cluster build")
        if not any(s.name == SERVICE for s in client.guest_service.list()):
            result.update(status="unavailable", note=f"guest service {SERVICE} missing", cleanup_ok=True, seconds=0.0)
            return result
        source = SOURCE.read_bytes()
        network = client.network.create(name="cx-net")
        for name in ("db", "web", "client"):
            boot = client.disk.from_image("python:3.13-slim")
            disks.append(boot.id)
            client.disk.ready(boot.id, timeout=timeout, strict=True)
            kwargs: dict[str, Any] = {}
            if name == "web":
                kwargs["services"] = [(SERVICE, {
                    "quiesce": [_web_stop()],
                    "resume": [_web_cont()],
                    "hook_timeout_seconds": 20,
                })]
            elif name == "db":
                kwargs["services"] = [(SERVICE, {
                    "quiesce": [_db_stop()],
                    "resume": [_db_cont()],
                    "hook_timeout_seconds": 20,
                })]
            machine = client.machine.create(
                boot.id,
                name=f"cx-{name}",
                args=["sleep", "3600"],
                devices=[client.machine.device.net("eth0", network.id)],
                wait=False,
                timeout=timeout,
                **kwargs,
            )
            machines[name] = machine.id
            all_machine_ids.append(machine.id)
        for mid in machines.values():
            client.machine.until(mid, "running", timeout=timeout)
        addresses = {name: _ip(client, mid) for name, mid in machines.items()}
        result["addresses"] = addresses
        for mid in machines.values():
            client.machine.fs.write(mid, GUEST, source)
        web_id, db_id, client_id = machines["web"], machines["db"], machines["client"]
        client.machine.fs.write(web_id, "/run/cx.db", addresses["db"])
        db_process = client.machine.spawn(
            db_id, ["python3", GUEST, "db", "--workdir", BASE, "--port", str(DB_PORT)], keep=True
        )
        processes.append(db_process)
        db_process.end()
        _wait_file(client, db_id, f"{BASE}/ready-db", timeout)
        web_process = client.machine.spawn(
            web_id,
            ["python3", GUEST, "web", "--workdir", BASE, "--port", str(WEB_PORT),
             "--db-port", str(DB_PORT)],
            keep=True,
        )
        processes.append(web_process)
        web_process.end()
        _wait_file(client, web_id, f"{BASE}/ready-web", timeout)
        client_process = client.machine.spawn(
            client_id,
            ["python3", GUEST, "client", "--workdir", BASE, "--web", addresses["web"],
             "--port", str(WEB_PORT), "--threads", "8"],
            keep=True,
        )
        processes.append(client_process)
        client_process.end()
        _wait_acks(client, client_id, 120, timeout)
        _progress("guests-ready", build=build, guests=list(machines), threads=8)

        # Spaced independent control: capture web, keep writing, then db.
        pre_ind = set(_wait_acks(client, client_id, 120, timeout))
        web_point = client.machine.capture(web_id, name="cx-ind-web", wait=True, timeout=timeout).id
        points.append(web_point)
        _wait_growth(client, client_id, len(pre_ind), 12, timeout)
        db_point = client.machine.capture(db_id, name="cx-ind-db", wait=True, timeout=timeout).id
        points.append(db_point)
        post_ind = set(_acks(client, client_id))
        window_ind = sorted(post_ind - pre_ind)
        fork_web = _fork(client, web_point, timeout, all_machine_ids, disks)
        fork_db = _fork(client, db_point, timeout, all_machine_ids, disks)
        _stop_fork_workload(client, fork_web, timeout)
        _stop_fork_workload(client, fork_db, timeout)
        time.sleep(0.1)
        ind_web_dump = _dump(client, fork_web, timeout)
        ind_db_dump = _dump(client, fork_db, timeout)
        ind_web = set(ind_web_dump["files"].get("web", []))
        ind_cache = set(ind_web_dump["files"].get("cache", []))
        ind_db = set(ind_db_dump["files"].get("db", []))
        ind_digests = {
            "web": ind_web_dump["sha256"].get("web"),
            "cache": ind_web_dump["sha256"].get("cache"),
            "db": ind_db_dump["sha256"].get("db"),
        }
        ind_equal = ind_web == ind_cache == ind_db and len(set(ind_digests.values())) == 1
        result["independent"] = {
            "points": {"web": web_point, "db": db_point},
            "pre_acked": len(pre_ind),
            "window_acks": len(window_ind),
            "window_missing_from_web": len(set(window_ind) - ind_web),
            "window_missing_from_db": len(set(window_ind) - ind_db),
            "counts": {"web": len(ind_web), "cache": len(ind_cache), "db": len(ind_db)},
            "equal": ind_equal,
            "web_cache_equal": ind_web == ind_cache and ind_digests["web"] == ind_digests["cache"],
            "covers_pre_web": pre_ind <= ind_web,
            "covers_pre_db": pre_ind <= ind_db,
            "digests": ind_digests,
            "pre_acked_ids": sorted(pre_ind),
            "window_ack_ids": window_ind,
            "rows": {
                "web": ind_web_dump.get("rows", {}).get("web", []),
                "cache": ind_web_dump.get("rows", {}).get("cache", []),
                "db": ind_db_dump.get("rows", {}).get("db", []),
            },
        }
        _capture_progress("independent", result["independent"])
        # Transaction repair: start the restored db guest's server and
        # replay its durable order log into the restored web/cache SQLite files
        # over the restored network. Partial commits from the capture window
        # converge to one payload-equal ledger.
        restored_db_ip = _ip(client, fork_db)
        client.machine.exec(
            fork_db, ["sh", "-c", f"rm -f {BASE}/ready-db {BASE}/db-status.json; true"],
            timeout=min(timeout, 30.0),
        )
        db_recover = client.machine.spawn(
            fork_db,
            ["python3", GUEST, "db", "--workdir", BASE, "--port", str(DB_PORT + 200)],
            keep=True,
        )
        processes.append(db_recover)
        db_recover.end()
        _wait_file(client, fork_db, f"{BASE}/ready-db", timeout)
        recovery_report = _exec_json(
            client, fork_web,
            ["python3", GUEST, "recover", "--workdir", BASE,
             "--db-host", restored_db_ip, "--db-port", str(DB_PORT + 200)],
            min(timeout, 180.0),
        )
        _stop_fork_workload(client, fork_db, timeout, kill=True)
        rec_web_dump = _dump(client, fork_web, timeout)
        rec_db_dump = _dump(client, fork_db, timeout)
        rec_digests = {
            "web": rec_web_dump["sha256"].get("web"),
            "cache": rec_web_dump["sha256"].get("cache"),
            "db": rec_db_dump["sha256"].get("db"),
        }
        rec_counts = {
            "web": rec_web_dump["counts"].get("web"),
            "cache": rec_web_dump["counts"].get("cache"),
            "db": rec_db_dump["counts"].get("db"),
        }
        rec_equal = (
            recovery_report.get("equal") is True
            and len(set(rec_counts.values())) == 1
            and len(set(rec_digests.values())) == 1
        )
        result["independent"]["recovered"] = {
            "report": recovery_report,
            "counts": rec_counts,
            "digests": rec_digests,
            "equal": rec_equal,
            "rows": {
                "web": rec_web_dump.get("rows", {}).get("web", []),
                "cache": rec_web_dump.get("rows", {}).get("cache", []),
                "db": rec_db_dump.get("rows", {}).get("db", []),
            },
        }
        _progress("recovery", before=result["independent"]["counts"], after=rec_counts,
                  equal=rec_equal, conflicts=len(recovery_report["conflicts"]))
        if not rec_equal:
            errors.append("independent partial-commit recovery did not converge all tiers")
        if int((recovery_report.get("repaired") or {}).get("web", 0)) <= 0:
            errors.append("independent recovery repaired no missing web rows")
        if not window_ind:
            errors.append("independent window had no acknowledged orders")
        if not set(window_ind) - ind_web:
            errors.append("independent web restore did not miss window acknowledgments")
        if ind_equal:
            errors.append("independent restores unexpectedly agreed across all tiers")
        if not (pre_ind <= ind_web and pre_ind <= ind_db):
            errors.append("independent restore lost a pre-capture acknowledgment")

        # Fair back-to-back control: capture web then immediately capture db
        # during the same concurrent write stream, with no forced wait between
        # the two captures. This measures the natural incidence of divergence
        # under concurrent writes without the spaced arm's injected gap.
        for trial in range(FAIR_TRIALS):
            pre_fair = set(_acks(client, client_id))
            fair_web_point = client.machine.capture(
                web_id, name=f"cx-fair-web-{trial}", wait=True, timeout=timeout
            ).id
            points.append(fair_web_point)
            fair_db_point = client.machine.capture(
                db_id, name=f"cx-fair-db-{trial}", wait=True, timeout=timeout
            ).id
            points.append(fair_db_point)
            post_fair = set(_acks(client, client_id))
            window_fair = sorted(post_fair - pre_fair)
            fork_fair_web = _fork(client, fair_web_point, timeout, all_machine_ids, disks)
            fork_fair_db = _fork(client, fair_db_point, timeout, all_machine_ids, disks)
            _stop_fork_workload(client, fork_fair_web, timeout)
            _stop_fork_workload(client, fork_fair_db, timeout)
            time.sleep(0.05)
            fair_web_dump = _dump(client, fork_fair_web, timeout)
            fair_db_dump = _dump(client, fork_fair_db, timeout)
            fair_web = set(fair_web_dump["files"].get("web", []))
            fair_cache = set(fair_web_dump["files"].get("cache", []))
            fair_db = set(fair_db_dump["files"].get("db", []))
            fair_digests = {
                "web": fair_web_dump["sha256"].get("web"),
                "cache": fair_web_dump["sha256"].get("cache"),
                "db": fair_db_dump["sha256"].get("db"),
            }
            fair_equal = (
                fair_web == fair_cache == fair_db
                and len(set(fair_digests.values())) == 1
            )
            result["fair"]["trials"].append(
                {
                    "points": {"web": fair_web_point, "db": fair_db_point},
                    "pre_acked": len(pre_fair),
                    "window_acks": len(window_fair),
                    "window_missing_from_web": len(set(window_fair) - fair_web),
                    "window_missing_from_db": len(set(window_fair) - fair_db),
                    "covers_pre_web": pre_fair <= fair_web,
                    "covers_pre_db": pre_fair <= fair_db,
                    "counts": {
                        "web": len(fair_web),
                        "cache": len(fair_cache),
                        "db": len(fair_db),
                    },
                    "equal": fair_equal,
                    "web_cache_equal": (
                        fair_web == fair_cache
                        and fair_digests["web"] == fair_digests["cache"]
                    ),
                    "digests": fair_digests,
                    "pre_acked_ids": sorted(pre_fair),
                    "window_ack_ids": window_fair,
                    "rows": {
                        "web": fair_web_dump.get("rows", {}).get("web", []),
                        "cache": fair_web_dump.get("rows", {}).get("cache", []),
                        "db": fair_db_dump.get("rows", {}).get("db", []),
                    },
                }
            )
            _capture_progress(f"fair-{trial + 1}", result["fair"]["trials"][-1])
            # Release inspected forks before allocating the next pair on one worker.
            for mid in (fork_fair_web, fork_fair_db):
                _remove_machine(client, mid, timeout, cleanup)
                all_machine_ids.remove(mid)
            if not fair_equal and not (pre_fair <= fair_web and pre_fair <= fair_db):
                errors.append(f"fair trial {trial} lost a pre-capture acknowledgment")
            if not (pre_fair <= fair_web and pre_fair <= fair_db):
                errors.append(f"fair trial {trial} pre-capture coverage failed")

        # Fleet Cut: close admission, drain active concurrent requests, capture both.
        pre_cut = set(_acks(client, client_id))
        before_client = _read_status(client, client_id, "client-status.json")
        before_server = _read_status(client, web_id, "web-status.json")
        busy_before = int(before_server.get("busy", 0))
        client_busy_before = int(before_client.get("busy", 0))
        cut = fleet_cut(client, [web_id, db_id], service=SERVICE, timeout=timeout, require_quiesce_commands=True)
        result["fleet"]["cut_id"] = cut.cut_id
        result["fleet"]["cut_status"] = cut.status
        result["fleet"]["quiesce_commands_executed"] = cut.quiesce_commands_executed
        if cut.status != "consistent":
            errors.append(f"Fleet Cut status {cut.status}: {cut.errors}")
            cleanup.extend(cut.cleanup_errors)
        else:
            point_ids = {name: cut.points[machines[name]] for name in ("web", "db")}
            points.extend(pid for pid in cut.points.values() if pid not in cut.removed)
            post_cut = set(_acks(client, client_id))
            time.sleep(0.2)
            after_server = _read_status(client, web_id, "web-status.json")
            after_client = _read_status(client, client_id, "client-status.json")
            busy_after = int(after_server.get("busy", 0))
            client_busy_after = int(after_client.get("busy", 0))
            window_cut = sorted(post_cut - pre_cut)
            fork_cut_web = _fork(client, point_ids["web"], timeout, all_machine_ids, disks)
            fork_cut_db = _fork(client, point_ids["db"], timeout, all_machine_ids, disks)
            _stop_fork_workload(client, fork_cut_web, timeout, kill=True)
            _stop_fork_workload(client, fork_cut_db, timeout, kill=True)
            time.sleep(0.05)
            cut_web_dump = _dump(client, fork_cut_web, timeout)
            cut_db_dump = _dump(client, fork_cut_db, timeout)
            cut_web = set(cut_web_dump["files"].get("web", []))
            cut_cache = set(cut_web_dump["files"].get("cache", []))
            cut_db = set(cut_db_dump["files"].get("db", []))
            cut_digests = {
                "web": cut_web_dump["sha256"].get("web"),
                "cache": cut_web_dump["sha256"].get("cache"),
                "db": cut_db_dump["sha256"].get("db"),
            }
            cut_equal = cut_web == cut_cache == cut_db and len(set(cut_digests.values())) == 1
            covered_cut = pre_cut <= cut_web
            window_in_cut = sum(1 for oid in window_cut if oid in cut_web)
            _progress("fleet-cut", busy=busy_after - busy_before,
                      client_busy=client_busy_after - client_busy_before, pre_acked=len(pre_cut),
                      window_acks=len(window_cut), window_restored=window_in_cut,
                      web=len(cut_web), cache=len(cut_cache), db=len(cut_db), equal=cut_equal)
            # Fresh restored network path: start fresh db + web servers on the
            # restored SQLite files and drive them with a concurrent 64-order client.
            restored_db_ip = _ip(client, fork_cut_db)
            client.machine.fs.write(fork_cut_web, "/run/cx.db", restored_db_ip)
            clean_web = client.machine.exec(
                fork_cut_web,
                ["sh", "-c",
                 f"rm -f /run/cx.fence /run/cx.refused /run/cx.drained "
                 f"{BASE}/ready-web {BASE}/ready-db {BASE}/web-status.json {BASE}/db-status.json; true"],
                timeout=min(timeout, 30.0),
            )
            clean_db = client.machine.exec(
                fork_cut_db,
                ["sh", "-c", f"rm -f {BASE}/ready-db {BASE}/db-status.json; true"],
                timeout=min(timeout, 30.0),
            )
            if not clean_web.ok or not clean_db.ok:
                raise RuntimeError(
                    f"fresh fork cleanup failed: {clean_web.error_text} {clean_db.error_text}"
                )
            db_fresh = client.machine.spawn(
                fork_cut_db,
                ["python3", GUEST, "db", "--workdir", BASE, "--port", str(DB_PORT + 100)],
                keep=True,
            )
            processes.append(db_fresh)
            db_fresh.end()
            _wait_file(client, fork_cut_db, f"{BASE}/ready-db", timeout)
            web_fresh = client.machine.spawn(
                fork_cut_web,
                ["python3", GUEST, "web", "--workdir", BASE, "--port", str(WEB_PORT + 100),
                 "--db-port", str(DB_PORT + 100)],
                keep=True,
            )
            processes.append(web_fresh)
            web_fresh.end()
            _wait_file(client, fork_cut_web, f"{BASE}/ready-web", timeout)
            fresh_result = _exec_json(
                client, fork_cut_web,
                ["python3", GUEST, "client", "--workdir", f"{BASE}-fresh",
                 "--web", "127.0.0.1", "--port", str(WEB_PORT + 100), "--threads", "8",
                 "--prefix", "fresh", "--count", str(FRESH_COUNT), "--max-errors", "50"],
                min(timeout, 180.0),
            )
            _stop_fork_workload(client, fork_cut_web, timeout, kill=True)
            _stop_fork_workload(client, fork_cut_db, timeout, kill=True)
            time.sleep(0.1)
            fresh_web_dump = _dump(client, fork_cut_web, timeout)
            fresh_db_dump = _dump(client, fork_cut_db, timeout)
            f_web = set(fresh_web_dump["files"].get("web", []))
            f_cache = set(fresh_web_dump["files"].get("cache", []))
            f_db = set(fresh_db_dump["files"].get("db", []))
            f_digests = {
                "web": fresh_web_dump["sha256"].get("web"),
                "cache": fresh_web_dump["sha256"].get("cache"),
                "db": fresh_db_dump["sha256"].get("db"),
            }
            expected_fresh = {f"fresh-{i:08d}" for i in range(1, FRESH_COUNT + 1)}
            fresh_equal = f_web == f_cache == f_db and len(set(f_digests.values())) == 1
            fresh_added = expected_fresh <= f_web
            result["fleet"].update(
                points=point_ids,
                pre_acked=len(pre_cut),
                window_acks=len(window_cut),
                window_acks_in_restored=window_in_cut,
                busy_before=busy_before,
                busy_after=busy_after,
                busy_window=busy_after - busy_before,
                client_busy_before=client_busy_before,
                client_busy_after=client_busy_after,
                client_busy_window=client_busy_after - client_busy_before,
                max_active=after_server.get("max_active"),
                counts={"web": len(cut_web), "cache": len(cut_cache), "db": len(cut_db)},
                equal=cut_equal,
                covers_pre=covered_cut,
                digests=cut_digests,
                pre_acked_ids=sorted(pre_cut),
                window_ack_ids=window_cut,
                rows={
                    "web": cut_web_dump.get("rows", {}).get("web", []),
                    "cache": cut_web_dump.get("rows", {}).get("cache", []),
                    "db": cut_db_dump.get("rows", {}).get("db", []),
                },
                fresh={
                    "count": FRESH_COUNT,
                    "client_result": fresh_result,
                    "counts": {"web": len(f_web), "cache": len(f_cache), "db": len(f_db)},
                    "equal": fresh_equal,
                    "added": fresh_added,
                    "digests": f_digests,
                    "rows": {
                        "web": fresh_web_dump.get("rows", {}).get("web", []),
                        "cache": fresh_web_dump.get("rows", {}).get("cache", []),
                        "db": fresh_db_dump.get("rows", {}).get("db", []),
                    },
                },
            )
            _progress("fresh", counts=result["fleet"]["fresh"]["counts"], equal=fresh_equal,
                      acked=fresh_result.get("acked"), errors=fresh_result.get("errors"))
            if not cut_equal:
                errors.append("Fleet Cut restored SQLite files disagree")
            if not covered_cut:
                errors.append("Fleet Cut restore lost a pre-cut acknowledged order")
            if busy_after <= busy_before or client_busy_after <= client_busy_before:
                errors.append("no client-visible busy refusal during Fleet Cut")
            if (
                fresh_result.get("acked") != FRESH_COUNT
                or fresh_result.get("errors") != 0
                or not fresh_equal
                or not fresh_added
            ):
                errors.append("fresh concurrent network batch failed or disagreed after restore")
        if not errors:
            result["status"] = "consistent"
    except Exception as error:
        errors.append(f"{type(error).__name__}: {error}")
    finally:
        _progress("cleanup", status=result["status"], seconds=time.monotonic() - started)
        for process in processes:
            with contextlib.suppress(Exception):
                process.cancel()
        for mid in all_machine_ids:
            if mid not in machines.values():
                _remove_machine(client, mid, timeout, cleanup)
        for point in dict.fromkeys(points):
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
        _progress("done", status=result["status"], seconds=result["seconds"],
                  cleanup_ok=result["cleanup_ok"], errors=len(errors), cleanup_errors=len(cleanup))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default=os.getenv("VIRTAX_API"))
    parser.add_argument("--api-key", default=os.getenv("VIRTAX_API_KEY"))
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--timeout", type=float, default=480.0)
    args = parser.parse_args()
    if not args.api:
        parser.error("--api or VIRTAX_API is required")
    with virtax_flow.connect(args.api, args.api_key, timeout=args.timeout) as client:
        result = run(client, timeout=args.timeout)
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=2) + "\n")
    summary = {
        k: result[k] for k in ("status", "seconds", "cleanup_ok", "errors", "cleanup_errors")
    }
    summary["independent"] = result.get("independent")
    summary["fleet"] = result.get("fleet")
    print(json.dumps(summary, indent=2))
    return 0 if result["status"] == "consistent" else 1


if __name__ == "__main__":
    raise SystemExit(main())
