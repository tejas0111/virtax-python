"""Coordinate an application fence across a set of virtax memory points."""

from __future__ import annotations

import json
import math
import time
from collections.abc import Sequence
from copy import copy
from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4

from .client import Client
from .errors import UnavailableError
from .guest_service import QUIESCE, RESUME, validate_cut, validate_participants


@dataclass
class FleetCutReport:
    cut_id: str
    machines: list[str]
    status: str = "prepare-failed"
    points: dict[str, str] = field(default_factory=dict)
    prepared: list[str] = field(default_factory=list)
    resumed: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    cleanup_errors: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    seconds: float = 0.0

    @property
    def cleanup_ok(self) -> bool:
        return not self.cleanup_errors

    def as_dict(self) -> dict[str, Any]:
        return {**asdict(self), "cleanup_ok": self.cleanup_ok}

    def format(self) -> str:
        lines = [f"fleet-cut {self.cut_id}  {self.status}  {self.seconds:.3f}s"]
        for mid in self.machines:
            point = self.points.get(mid, "-")
            disposition = " (removed)" if point in self.removed else ""
            lines.append(
                f"  {mid} -> {point}{disposition}  prepared={mid in self.prepared}"
                f" resumed={mid in self.resumed}"
            )
        lines.extend(f"  error: {error}" for error in self.errors)
        lines.extend(f"  cleanup: {error}" for error in self.cleanup_errors)
        return "\n".join(lines)


def _bounded(client: Client, timeout: float) -> Client:
    # Capture(wait=False) and Remove use the SDK default rather than a per-call
    # timeout. Scope that default to these operations, never the shared client.
    if not isinstance(client, Client):
        return client
    scoped = copy(client)
    scoped._timeout = timeout
    scoped._follow_leader = False  # only the channel owner may replace it
    scoped.machine = copy(client.machine)
    scoped.point = copy(client.point)
    scoped.machine._client = scoped
    scoped.point._client = scoped
    return scoped


def _barrier(
    client: Client, mid: str, service: str, method: str, report: FleetCutReport, timeout: float
) -> None:
    request: dict[str, Any] = {"cut": report.cut_id}
    if method == QUIESCE:
        request["participants"] = report.machines
    raw = client.machine.call(mid, service, method, json.dumps(request).encode(), timeout=timeout)
    reply = json.loads(raw)
    if not isinstance(reply, dict) or reply.get("ok") is not True:
        raise ValueError(
            reply.get("error", "barrier rejected")
            if isinstance(reply, dict)
            else "invalid barrier response"
        )
    if reply.get("cut", report.cut_id) != report.cut_id or reply.get("machine", mid) != mid:
        raise ValueError("barrier response for another machine or cut")


def validate_options(service: str, timeout: float | None, poll: float = 0.05) -> float:
    if not isinstance(service, str) or not service.strip():
        raise ValueError("service must be nonempty")
    budget = 60.0 if timeout is None else timeout
    for name, value in (("timeout", budget), ("poll", poll)):
        if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be finite and positive")
    return budget


def fleet_cut(
    client: Client,
    machines: Sequence[str],
    *,
    service: str = "virtax-flow",
    timeout: float | None = None,
    keep_on_failure: bool = False,
    poll: float = 0.05,
    cut_id: str | None = None,
) -> FleetCutReport:
    """Fence all writers before capturing. Each RPC gets its own timeout in seconds.

    Point.Ready blocks server-side, so ``poll`` is reserved for polling backends.
    A cut ID must never be reused for a different attempt.
    """
    participants = validate_participants(list(machines))
    cut = validate_cut(uuid4().hex if cut_id is None else cut_id)
    budget = validate_options(service, timeout, poll)
    bounded = _bounded(client, budget)
    report = FleetCutReport(cut, participants)
    attempted: list[str] = []
    started = time.monotonic()
    phase = "quiesce"
    try:
        for mid in participants:
            attempted.append(mid)  # a missing reply does not mean no side effects
            _barrier(client, mid, service, QUIESCE, report, budget)
            report.prepared.append(mid)
        report.status = "capture-failed"
        phase = "capture"
        for mid in participants:
            point = bounded.machine.capture(
                mid, wait=False, timeout=budget, labels={"virtax_flow.fleet_cut": cut}
            )
            report.points[mid] = point.id
        phase = "ready"
        for mid in participants:
            client.point.ready(report.points[mid], timeout=budget, strict=True)
        report.status = "consistent"
    except Exception as error:
        report.errors.append(f"{phase} {mid}: {error}")
        if phase == "capture" and isinstance(error, (TimeoutError, UnavailableError)):
            # Labels are discoverable, not proof of ownership. Never delete by label.
            report.cleanup_errors.append(
                f"capture outcome uncertain for {mid}; inspect virtax_flow.fleet_cut={cut}"
            )
    finally:
        rollback = report.status != "consistent"
        # Release the application first: slow point deletion must not prolong downtime.
        for mid in attempted:
            try:
                _barrier(client, mid, service, RESUME, report, budget)
                report.resumed.append(mid)
            except Exception as error:
                message = f"resume {mid}: {error}"
                if rollback:
                    report.cleanup_errors.append(message)
                else:
                    report.errors.append(message)
                    report.status = "resume-incomplete"
        if rollback and not keep_on_failure:
            for pid in report.points.values():
                try:
                    bounded.point.remove(pid)
                    report.removed.append(pid)
                except Exception as error:
                    report.cleanup_errors.append(f"remove {pid}: {error}")
        report.seconds = time.monotonic() - started
    return report
