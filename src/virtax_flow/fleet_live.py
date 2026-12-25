"""Collect guest and control-plane evidence for a disposable three-machine cut."""

import json
import time
from contextlib import suppress
from typing import Any

from .bisect import _remove_disk_quietly
from .client import Client
from .errors import VirtaxError
from .fleet import FleetCutReport, fleet_cut, validate_options

_CONFIG = {"quiesce": ["sync"], "resume": ["sync"], "hook_timeout_seconds": 4}


def _hooks(client: Client, mid: str, service: str, timeout: float) -> dict[str, Any]:
    data = json.loads(
        client.machine.call(mid, service, "/virtax.flow.State/Hooks", timeout=timeout)
    )
    if data["machine"] != mid or data["service"] != service:
        raise ValueError(f"{mid}: wrong machine or service in Hooks response")
    return data


def _configured(client: Client, mid: str, service: str, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    reason = "missing started Configure"
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            data = _hooks(client, mid, service, min(remaining, 1.0))
        except VirtaxError as error:
            reason = f"Hooks unavailable: {error}"
        else:
            reason = "missing started Configure"
            if any(c["machine"] == mid and c["why"] == "started" for c in data["configures"]):
                if all(data["config"].get(k) == v for k, v in _CONFIG.items()):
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
    disks: list[str] = []
    errors: list[str] = []
    cleanup: list[str] = []
    cut = None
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
    }
    try:
        validate_options(service, timeout)
        if not any(s.name == service for s in client.guest_service.list()):
            result.update(status="unavailable", note=f"Guest service {service} is not registered")
            return result

        for _ in range(3):
            disk = client.disk.from_image(image)
            disks.append(disk.id)
            client.disk.ready(disk.id, timeout=timeout, strict=True)
        for name, boot in zip(("fleet-a", "fleet-b", "fleet-c"), disks, strict=True):
            mid = client.machine.create(
                boot,
                name=name,
                command=["sleep", "infinity"],
                services=[(service, _CONFIG)],
                wait=False,
                timeout=timeout,
            ).id
            machines.append(mid)
            client.machine.until(mid, "running", timeout=timeout)
            _configured(client, mid, service, timeout)

        cut = fleet_cut(client, machines, service=service, timeout=timeout)
        result.update(cut_id=cut.cut_id, points=cut.points, report=cut.as_dict())
        errors.extend(cut.errors)
        cleanup.extend(cut.cleanup_errors)
        if cut.status == "consistent":
            result["hooks"] = _verify(client, cut, service, timeout, errors)
            if not errors:
                result["status"] = "consistent"
    except Exception as error:
        errors.append(f"{type(error).__name__}: {error}")
    finally:
        # Release frozen disks before asking machine.remove to delete attached disks.
        if cut:
            for pid in cut.points.values():
                if pid not in cut.removed:
                    try:
                        client.point.remove(pid)
                    except Exception as error:
                        cleanup.append(f"remove point {pid}: {error}")
        for mid in machines:
            try:
                client.machine.stop(mid)
                client.machine.until(mid, "stopped", timeout=timeout)
            except Exception as error:
                cleanup.append(f"stop {mid}: {error}")
            try:
                client.machine.remove(mid, disks="all")
            except Exception as error:
                cleanup.append(f"remove machine {mid}: {error}")
        for did in reversed(disks):
            try:
                _remove_disk_quietly(client, did)
            except Exception as error:
                cleanup.append(f"remove disk {did}: {error}")
        if cleanup:
            result["status"] = "failed"
        result.update(cleanup_ok=not cleanup, seconds=time.monotonic() - started)
    return result
