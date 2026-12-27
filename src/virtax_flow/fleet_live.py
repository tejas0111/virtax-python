"""Collect guest and control-plane evidence for a disposable three-machine cut."""

import json
import shlex
import time
from contextlib import suppress
from pathlib import Path
from typing import Any

from .bisect import _remove_disk_quietly
from .client import Client
from .errors import VirtaxError
from .fleet import FleetCutReport, fleet_cut, validate_options

_CONFIG = {"quiesce": ["sync"], "resume": ["sync"], "hook_timeout_seconds": 4}
_WRITER = "/opt/fleet_writer.py"
_EPOCH = "/run/fleet.epoch"
_PID = "/run/fleet.pid"
_FENCE = "/run/fleet.fence"


def fence_commands(
    pid_file: str = _PID, epoch_file: str = _EPOCH, fence_file: str = _FENCE
) -> tuple[str, str]:
    """Use the same /bin/sh fence in the guest and the local process demo."""
    load = f"""pid=$(cat {shlex.quote(pid_file)}) || exit 1
case "$pid" in ''|*[!0-9]*) exit 1;; esac
[ "$pid" -gt 1 ] && [ "$pid" -le 4194304 ] || exit 1
# Guest hooks can run in the guest's root PID namespace, where the writer's own
# pid is not visible. Find the one live writer by its command line instead.
cmd=$(tr '\\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null)
case "$cmd" in
    *fleet_writer.py*) ;;
    *)
        found=
        for entry in /proc/[0-9]*; do
            other=${{entry#/proc/}}
            [ "$other" = "$$" ] && continue
            cmd=$(tr '\\0' ' ' < "$entry/cmdline" 2>/dev/null) || continue
            case "$cmd" in *fleet_writer.py*) found=$other; break ;; esac
        done
        [ -n "$found" ] || exit 1
        pid=$found
        ;;
esac
[ "$pid" -gt 1 ] && [ "$pid" -le 4194304 ] || exit 1
"""
    stop = (
        load
        + f"""epoch={shlex.quote(epoch_file)}
fence={shlex.quote(fence_file)}
kill -STOP "$pid" || exit 1
i=0
while [ "$i" -lt 100 ]; do
    while read -r key state rest; do
        [ "$key" = State: ] || continue
        if [ "$state" = T ]; then
            cat "$epoch" > "$fence.tmp" && mv "$fence.tmp" "$fence" || exit 1
            exit 0
        fi
        break
    done < "/proc/$pid/status" || exit 1
    i=$((i+1))
    sleep 0.02
done
exit 1"""
    )
    return stop, load + 'kill -CONT "$pid"'


def _wait_epoch(client: Client, mid: str, minimum: int, timeout: float) -> int:
    deadline = time.monotonic() + timeout
    last: int | str = "unreadable"
    while time.monotonic() < deadline:
        try:
            last = int(client.machine.fs.read_text(mid, _EPOCH))
            if last >= minimum:
                return last
        except (VirtaxError, FileNotFoundError) as error:
            last = str(error)
        time.sleep(0.05)
    raise TimeoutError(f"{mid}: expected epoch >= {minimum}, last: {last}")


def _writer_source(repo: Path | None = None) -> bytes:
    root = Path(__file__).resolve().parents[2] if repo is None else repo
    candidate = root / "guest/fleet_writer.py"
    if candidate.is_file():
        return candidate.read_bytes()
    from importlib.resources import files

    return files("virtax_flow").joinpath("_agent/fleet_writer.py").read_bytes()


def _start_writer(
    client: Client, mid: str, timeout: float, keepalive: list[Any] | None = None
) -> int:
    client.machine.fs.write(mid, _WRITER, _writer_source())
    process = client.machine.spawn(mid, ["python3", _WRITER], keep=True)
    if keepalive is not None:
        # Dropping the Process can close its bidi stream and take the writer with it.
        keepalive.append(process)
    process.end()
    _wait_epoch(client, mid, 2, timeout)
    return int(client.machine.fs.read_text(mid, _PID))


def _remove_machine(client: Client, mid: str, timeout: float, cleanup: list[str]) -> None:
    try:
        client.machine.stop(mid)
        client.machine.until(mid, "stopped", timeout=timeout)
    except Exception as error:
        cleanup.append(f"stop {mid}: {error}")
    try:
        client.machine.remove(mid, disks="all")
    except Exception as error:
        cleanup.append(f"remove machine {mid}: {error}")


def _restored_epoch(
    client: Client,
    point: str,
    service: str,
    cut_id: str,
    timeout: float,
    disks: list[str],
    cleanup: list[str],
) -> tuple[int, int]:
    # Track the copy before waiting for readiness, even if placement later fails.
    boot = client.point.get(point).disks["boot"]
    copy = client.disk.copy(boot).id
    disks.append(copy)
    client.disk.ready(copy, strict=True, timeout=timeout)
    fork = client.machine.create(point=point, point_disk=copy, wait=False).id
    try:
        client.machine.until(fork, "running", timeout=timeout)
        restored = int(client.machine.fs.read_text(fork, _EPOCH))
        hooks = json.loads(client.machine.call(fork, service, "/virtax.flow.State/Hooks", timeout=timeout))
        if hooks.get("cut") != cut_id or hooks.get("quiesced") is not True:
            raise ValueError(
                f"restored guest does not own cut {cut_id}: "
                f"cut={hooks.get('cut')} quiesced={hooks.get('quiesced')}"
            )
        raw = client.machine.call(
            fork, service, "/virtax.flow.State/Resume",
            json.dumps({"cut": cut_id}).encode(), timeout=timeout,
        )
        reply = json.loads(raw)
        if not isinstance(reply, dict) or reply.get("ok") is not True:
            raise ValueError(f"restored guest refused Resume: {reply}")
        advanced = _wait_epoch(client, fork, restored + 1, timeout)
        return restored, advanced
    finally:
        _remove_machine(client, fork, timeout, cleanup)


def _verify_workload(
    client: Client,
    cut: FleetCutReport,
    service: str,
    evidence: dict[str, Any],
    timeout: float,
    disks: list[str],
    cleanup: list[str],
    errors: list[str],
) -> None:
    records = evidence["machines"]
    for mid in cut.machines:
        try:
            fence = int(client.machine.fs.read_text(mid, _FENCE))
            records[mid]["fence_epoch"] = fence
            if fence < 2:
                raise ValueError(f"invalid fence epoch {fence}")
            records[mid]["live_after_epoch"] = _wait_epoch(client, mid, fence + 1, timeout)
        except Exception as error:
            errors.append(f"{mid}: live writer verification failed: {error}")
    evidence["resumed_advanced"] = all(r["live_after_epoch"] is not None for r in records.values())
    for mid, point in cut.points.items():
        try:
            restored, advanced = _restored_epoch(
                client, point, service, cut.cut_id, timeout, disks, cleanup
            )
            records[mid]["restored_epoch"] = restored
            records[mid]["restored_live_after_epoch"] = advanced
            fence = records[mid]["fence_epoch"]
            if restored != fence:
                raise ValueError(f"restored epoch {restored} != fence epoch {fence}")
            if advanced <= restored:
                raise ValueError(f"restored writer did not advance past {restored}")
            evidence["restored_equal"].append(mid)
        except Exception as error:
            errors.append(f"{mid}: restore {point} verification failed: {error}")


def _hooks(client: Client, mid: str, service: str, timeout: float) -> dict[str, Any]:
    data = json.loads(
        client.machine.call(mid, service, "/virtax.flow.State/Hooks", timeout=timeout)
    )
    if data["machine"] != mid or data["service"] != service:
        raise ValueError(f"{mid}: wrong machine or service in Hooks response")
    return data


def _configured(
    client: Client, mid: str, service: str, timeout: float, config: dict[str, Any]
) -> None:
    deadline = time.monotonic() + timeout
    reason = "missing started Configure"
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            data = _hooks(client, mid, service, min(remaining, 1.0))
        except (VirtaxError, ValueError) as error:
            reason = f"Hooks unavailable: {error}"
        else:
            reason = "missing started Configure"
            if any(c["machine"] == mid and c["why"] == "started" for c in data["configures"]):
                if all(data["config"].get(k) == v for k, v in config.items()):
                    return
                reason = "quiesce/resume configuration mismatch"
        time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
    raise TimeoutError(f"{mid}: {reason}")


def _verify(
    client: Client, cut: FleetCutReport, service: str, timeout: float, errors: list[str]
) -> list[dict[str, Any]]:
    hooks = []
    for mid in cut.machines:
        try:
            data = _hooks(client, mid, service, timeout)
            if data["quiesced"] is not False or data["cut"] is not None:
                errors.append(f"{mid}: cut not released")
            audit = [
                e for e in data["audit"] if e.get("machine") == mid and e.get("cut") == cut.cut_id
            ]
            ok = {e["moment"] for e in audit if e.get("ok") is True}
            hooks.append(
                {
                    "machine": mid,
                    "quiesce_ok": "quiesce" in ok,
                    "resume_ok": "resume" in ok,
                    "audit_moments": [e["moment"] for e in audit],
                }
            )
            for moment in ("quiesce", "resume"):
                if moment not in ok:
                    errors.append(f"{mid}: missing successful {moment} for {cut.cut_id}")
        except Exception as error:
            errors.append(f"{mid}: Hooks verification failed: {error}")
        try:
            pid = cut.points[mid]
            point = client.point.get(pid)
            if point.of != mid or point.labels.get("virtax_flow.fleet_cut") != cut.cut_id:
                errors.append(f"{mid}: {pid} source or fleet_cut label mismatch")
            client.point.ready(pid, strict=True, timeout=timeout)
        except Exception as error:
            errors.append(f"{mid}: point verification failed: {error}")
    return hooks


def run_fleet_cut_proof(
    client: Client,
    *,
    service: str = "virtax-flow",
    image: str = "python:3.13-slim",
    timeout: float = 120.0,
    workload: bool = True,
) -> dict[str, Any]:
    """Exercise registered guests, preserving evidence even on verification or cleanup failure."""
    started = time.monotonic()
    build = ""
    with suppress(Exception):
        build = str(client.cluster.version().build)
    backend = {
        "build": build,
        "simulated": build == "virtax-fake",
        "endpoint": client.endpoint.target,
    }
    machines: list[str] = []
    writers: list[Any] = []
    disks: list[str] = []
    errors: list[str] = []
    cleanup: list[str] = []
    cut = None
    evidence: dict[str, Any] = {
        "enabled": False,
        "machines": {},
        "restored_equal": [],
        "resumed_advanced": False,
    }
    result: dict[str, Any] = {
        "status": "failed",
        "backend": backend,
        "cut_id": None,
        "machines": machines,
        "points": {},
        "hooks": [],
        "report": None,
        "errors": errors,
        "cleanup_errors": cleanup,
        "workload": evidence,
    }
    try:
        validate_options(service, timeout)
        if not any(s.name == service for s in client.guest_service.list()):
            result.update(status="unavailable", note=f"Guest service {service} is not registered")
            return result

        config = _CONFIG
        if workload and backend["simulated"]:
            evidence["note"] = "Protocol only: simulated guest hooks run on the host"
        elif workload:
            if not build:
                raise ValueError("cannot run writer hooks without a verified backend build")
            evidence["enabled"] = True
            stop, resume = fence_commands()
            config = {**_CONFIG, "quiesce": [stop], "resume": [resume]}
        for _ in range(3):
            disk = client.disk.from_image(image)
            disks.append(disk.id)
            client.disk.ready(disk.id, timeout=timeout, strict=True)
        for name, boot in zip(("fleet-a", "fleet-b", "fleet-c"), disks, strict=True):
            mid = client.machine.create(
                boot,
                name=name,
                args=["sleep", "3600"],
                services=[(service, config)],
                wait=False,
                timeout=timeout,
            ).id
            machines.append(mid)
            client.machine.until(mid, "running", timeout=timeout)
            _configured(client, mid, service, timeout, config)
            if evidence["enabled"]:
                record: dict[str, int | None] = {
                    "writer_pid": None,
                    "fence_epoch": None,
                    "live_after_epoch": None,
                    "restored_epoch": None,
                    "restored_live_after_epoch": None,
                }
                evidence["machines"][mid] = record
                record["writer_pid"] = _start_writer(client, mid, timeout, writers)

        cut = fleet_cut(client, machines, service=service, timeout=timeout, require_quiesce_commands=True)
        result.update(cut_id=cut.cut_id, points=cut.points, report=cut.as_dict())
        errors.extend(cut.errors)
        cleanup.extend(cut.cleanup_errors)
        if cut.status == "consistent":
            result["hooks"] = _verify(client, cut, service, timeout, errors)
            if evidence["enabled"]:
                _verify_workload(client, cut, service, evidence, timeout, disks, cleanup, errors)
            if not errors:
                result["status"] = "consistent"
    except Exception as error:
        errors.append(f"{type(error).__name__}: {error}")
    finally:
        for process in writers:
            with suppress(Exception):
                process.cancel()
        # Release frozen disks before asking machine.remove to delete attached disks.
        if cut:
            for pid in cut.points.values():
                if pid not in cut.removed:
                    try:
                        client.point.remove(pid)
                    except Exception as error:
                        cleanup.append(f"remove point {pid}: {error}")
        for mid in machines:
            _remove_machine(client, mid, timeout, cleanup)
        for did in reversed(disks):
            try:
                _remove_disk_quietly(client, did)
            except Exception as error:
                cleanup.append(f"remove disk {did}: {error}")
        if cleanup:
            result["status"] = "failed"
        result.update(cleanup_ok=not cleanup, seconds=time.monotonic() - started)
    return result
