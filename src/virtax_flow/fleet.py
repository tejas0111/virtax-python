"""Coordinate an application fence across a set of virtax memory points."""

from __future__ import annotations

import json
import math
import os
import tempfile
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from copy import copy
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

from . import ids
from .client import Client
from .errors import ConflictError, MissingError, UnavailableError
from .guest_service import QUIESCE, RESUME, validate_cut, validate_participants

_TERMINAL = {"done", "aborted", "recovered", "recovery-incomplete"}
_ACTIVE = {"preparing", "capturing", "ready", "resuming", "recovering"}
_PHASES = _TERMINAL | _ACTIVE
_REPLACEABLE = {"done"}
# The existing demo owns its client and calls fleet_cut internally.
_demo_journal: ContextVar[str | None] = ContextVar("demo_journal", default=None)


@contextmanager
def _locked(path: Path | None) -> Iterator[None]:
    if path is None:
        yield
        return
    try:
        import fcntl
    except ImportError as error:
        raise ValueError("Fleet Cut journals require POSIX flock") from error
    lock = path.with_name(path.name + ".lock")
    with lock.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError(f"journal locked: {path}") from error
        # A prior holder may have unlinked this inode between open and flock.
        if not os.path.samestat(os.fstat(handle.fileno()), lock.stat()):
            raise ValueError(f"journal lock changed: {path}")
        # Closing the handle releases flock; the lock file stays to avoid an inode race.
        yield


def _write(path: Path, data: dict[str, Any], phase: str, **changes: Any) -> None:
    data.update(changes, phase=phase, updated_at=time.time())
    with tempfile.NamedTemporaryFile(
        dir=path.parent, suffix=".tmp", mode="w", encoding="utf-8", delete=False
    ) as tmp:
        try:
            json.dump(data, tmp, indent=2)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def _read(path: Path, *, replacing: bool = False) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if replacing and isinstance(data, dict) and isinstance(data.get("phase"), str):
        phase = data["phase"]
        if phase in _ACTIVE or phase not in _PHASES:
            raise ValueError("active journal; recover first")
        if (
            phase not in _REPLACEABLE
            or data.get("status") != "consistent"
            or data.get("cleanup_ok") is not True
        ):
            raise ValueError(f"unresolved journal ({phase}); recover first or use a fresh path")
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("expected Fleet Cut journal version 1")
    validate_cut(data.get("cut_id"))
    machines = validate_participants(data.get("machines"))
    validate_options(data.get("service", "virtax-flow"), None)
    if not isinstance(data.get("phase"), str) or data["phase"] not in _PHASES:
        raise ValueError("invalid journal phase")
    points = data.get("points")
    if not isinstance(points, dict) or not points.keys() <= set(machines):
        raise ValueError("invalid journal points")
    for pid in points.values():
        try:
            checked = ids.point(pid)
        except ValueError as error:
            raise ValueError("invalid journal point id") from error
        if any(c.isspace() for c in checked):
            raise ValueError("invalid journal point id")
    if len(set(points.values())) != len(points):
        raise ValueError("duplicate journal point")
    for key, allowed in (("prepared", set(machines)), ("removed", set(points.values()))):
        values = data.get(key, [])
        if (
            not isinstance(values, list)
            or any(not isinstance(v, str) or v not in allowed for v in values)
            or len(set(values)) != len(values)
        ):
            raise ValueError(f"invalid journal {key}")
    invalid_removed = data.get("removed_invalid", [])
    if (
        not isinstance(invalid_removed, list)
        or any(
            not isinstance(v, str) or v not in set(points.values())
            for v in invalid_removed
        )
        or len(set(invalid_removed)) != len(invalid_removed)
        or not set(invalid_removed) <= set(data.get("removed", []))
    ):
        raise ValueError("invalid journal removed_invalid")
    unverified_removed = data.get("removed_unverified", [])
    if (
        not isinstance(unverified_removed, list)
        or any(
            not isinstance(v, str) or v not in set(points.values())
            for v in unverified_removed
        )
        or len(set(unverified_removed)) != len(unverified_removed)
        or not set(unverified_removed) <= set(data.get("removed", []))
    ):
        raise ValueError("invalid journal removed_unverified")
    return data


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
    quiesce_commands_executed: bool | None = None
    seconds: float = 0.0
    journal: str | None = None

    @property
    def points_ready(self) -> bool:
        """All Point.Ready calls succeeded, independent of application release."""
        return self.status in {"consistent", "resume-incomplete"}

    @property
    def application_consistency(self) -> str:
        """A generic barrier cannot verify application-specific invariants."""
        return "unverified"

    @property
    def cleanup_ok(self) -> bool:
        return not self.cleanup_errors

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.journal is None:
            del data["journal"]
        return {
            **data, "cleanup_ok": self.cleanup_ok, "points_ready": self.points_ready,
            "application_consistency": self.application_consistency,
        }

    def format(self) -> str:
        evidence = {True: "reported on all guests", False: "missing", None: "unknown"}
        lines = [
            f"fleet-cut {self.cut_id}  protocol: {self.status}  {self.seconds:.3f}s",
            f"  points ready: {'yes' if self.points_ready else 'no'}; "
            f"application consistency: {self.application_consistency}",
            f"  quiesce commands: {evidence[self.quiesce_commands_executed]}; "
            "verify the workload before promotion",
        ]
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


@dataclass
class FleetRecoveryReport:
    cut_id: str
    machines: list[str]
    status: str = "recovery-incomplete"
    resumed: list[str] = field(default_factory=list)
    released: list[str] = field(default_factory=list)
    points: dict[str, str] = field(default_factory=dict)
    removed: list[str] = field(default_factory=list)
    guest_states: dict[str, dict[str, Any]] = field(default_factory=dict)
    point_set: dict[str, Any] = field(
        default_factory=lambda: {"journaled": 0, "verified": [], "issues": [], "certified": False}
    )
    errors: list[str] = field(default_factory=list)
    cleanup_errors: list[str] = field(default_factory=list)
    seconds: float = 0.0

    @property
    def cleanup_ok(self) -> bool:
        return not self.cleanup_errors

    def as_dict(self) -> dict[str, Any]:
        return {**asdict(self), "cleanup_ok": self.cleanup_ok}

    def format(self) -> str:
        lines = [f"fleet-cut recovery {self.cut_id}  {self.status}  {self.seconds:.3f}s"]
        for mid in self.machines:
            state = self.guest_states[mid]
            action = (
                "resumed"
                if mid in self.resumed
                else "released"
                if mid in self.released
                else "idle"
                if state["ok"]
                else "unresolved"
            )
            lines.append(f"  {mid}  {action}  retained={self.points.get(mid, '-')}")
        lines.extend(f"  removed: {pid}" for pid in self.removed)
        if self.point_set.get("journaled"):
            label = "certified" if self.point_set.get("certified") else "unverified"
            lines.append(
                f"  point-set: {label} "
                f"({len(self.point_set.get('verified', []))}/{self.point_set['journaled']})"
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
    client: Client,
    mid: str,
    service: str,
    method: str,
    report: FleetCutReport | FleetRecoveryReport,
    timeout: float,
) -> dict[str, Any]:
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
    return reply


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
    journal: str | os.PathLike[str] | None = None,
    require_quiesce_commands: bool = True,
) -> FleetCutReport:
    """Fence all writers before capturing. Each RPC gets its own timeout in seconds.

    Point.Ready blocks server-side, so ``poll`` is reserved for polling backends.
    A cut ID must never be reused for a different attempt.
    By default, abort before capture unless every guest reports running quiesce
    commands. Pass ``require_quiesce_commands=False`` (CLI ``--checkpoint-only``)
    for protocol-only cuts. Even with commands, verify application invariants
    separately: a command count is execution evidence, not proof of consistency.
    """
    participants = validate_participants(list(machines))
    cut = validate_cut(uuid4().hex if cut_id is None else cut_id)
    budget = validate_options(service, timeout, poll)
    journal = _demo_journal.get() if journal is None else journal
    path = Path(journal) if journal is not None else None
    report = FleetCutReport(cut, participants, journal=str(path) if path else None)
    with _locked(path):
        if path is not None and path.exists():
            _read(path, replacing=True)
        return _run_cut(client, report, service, budget, keep_on_failure, path, require_quiesce_commands)


def _run_cut(
    client: Client,
    report: FleetCutReport,
    service: str,
    budget: float,
    keep_on_failure: bool,
    path: Path | None,
    require_quiesce_commands: bool,
) -> FleetCutReport:
    bounded = _bounded(client, budget)
    participants, cut = report.machines, report.cut_id
    data: dict[str, Any] = dict(version=1, service=service, started_at=time.time())
    write_error: OSError | None = None

    def save(stage: str, pending: str | None = None, *, cleanup: bool = False) -> None:
        nonlocal write_error
        if path is None:
            return
        try:
            snapshot = report.as_dict()
            if stage in {"preparing", "capturing"}:
                snapshot["status"] = "in-progress"
            elif stage == "ready":
                snapshot["status"] = "consistent"
            _write(path, data, stage, pending=pending, **snapshot)
        except OSError as error:
            # Stop taking new fences, but a broken disk must never block release.
            write_error = error
            if not cleanup:
                raise

    attempted: list[str] = []
    prepare_replies: dict[str, dict[str, Any]] = {}
    started = time.monotonic()
    phase = "quiesce"
    try:
        for mid in participants:
            save("preparing", mid)
            attempted.append(mid)  # a missing reply does not mean no side effects
            prepare_replies[mid] = _barrier(client, mid, service, QUIESCE, report, budget)
            report.prepared.append(mid)
            save("preparing")
        # Only a reply from this cut is execution evidence. Hooks describes
        # configuration, which may have changed or never have run.
        counts = [prepare_replies[mid].get("commands") for mid in participants]
        if any(type(n) is int and n == 0 for n in counts):
            report.quiesce_commands_executed = False
        elif all(type(n) is int and n > 0 for n in counts):
            report.quiesce_commands_executed = True
        if require_quiesce_commands and report.quiesce_commands_executed is not True:
            missing = [mid for mid, n in zip(participants, counts, strict=True)
                       if type(n) is not int or n <= 0]
            phase = "quiesce evidence"
            mid = ", ".join(missing)
            raise ValueError(
                "no positive command count; configure quiesce hooks or use "
                "--checkpoint-only for unverified points"
            )
        report.status = "capture-failed"
        phase = "capture"
        for mid in participants:
            save("capturing", mid)
            point = bounded.machine.capture(
                mid, wait=False, timeout=budget, labels={"virtax_flow.fleet_cut": cut}
            )
            report.points[mid] = point.id
            save("capturing")
        phase = "ready"
        for mid in participants:
            client.point.ready(report.points[mid], timeout=budget, strict=True)
        report.status = "consistent"
        save("ready")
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
            save("resuming", mid, cleanup=True)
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
            save("resuming", cleanup=True)
        if rollback and not keep_on_failure:
            for pid in report.points.values():
                save("resuming", pid, cleanup=True)
                try:
                    bounded.point.remove(pid)
                    report.removed.append(pid)
                except Exception as error:
                    report.cleanup_errors.append(f"remove {pid}: {error}")
                save("resuming", cleanup=True)
        report.seconds = time.monotonic() - started
    if write_error is not None:
        raise write_error
    save("done" if report.status == "consistent" else "aborted")
    return report


def _recover_guest(
    client: Client, mid: str, service: str, budget: float, report: FleetRecoveryReport
) -> None:
    state: dict[str, Any] = {"quiesced": None, "cut": None, "ok": False, "error": None}
    report.guest_states[mid] = state
    action = "Hooks"
    try:
        raw = client.machine.call(mid, service, "/virtax.flow.State/Hooks", timeout=budget)
        hooks = json.loads(raw)
        if (
            not isinstance(hooks, dict)
            or hooks.get("machine") != mid
            or hooks.get("service") != service
            or not isinstance(hooks.get("quiesced"), bool)
            or "cut" not in hooks
            or hooks.get("ok", True) is not True
        ):
            raise ValueError("invalid Hooks response")
        owner = hooks["cut"]
        state.update(cut=owner, quiesced=hooks["quiesced"])
        if owner is None:
            if hooks["quiesced"]:
                raise ValueError("quiesced without an owner")
            # Compensate even an apparently idle guest: a delayed Quiesce for
            # this cut may still arrive, and Resume reserves the cut as released.
            action = "release"
            _barrier(client, mid, service, RESUME, report, budget)
            report.released.append(mid)
        elif owner != report.cut_id:
            raise ValueError(f"cut conflict: owned by {owner}")
        else:
            action = "resume"
            _barrier(client, mid, service, RESUME, report, budget)
            report.resumed.append(mid)
        state["ok"] = True
    except Exception as error:
        state["error"] = str(error)
        report.errors.append(f"{action} {mid}: {error}")


def _note_point(report: FleetRecoveryReport, pid: str, code: str) -> None:
    report.point_set["issues"].append({"point": pid, "code": code})


def _recover_point(
    client: Client,
    mid: str,
    pid: str,
    cleanup: bool,
    report: FleetRecoveryReport,
    invalid_removed: set[str],
    unverified_removed: set[str],
) -> None:
    mismatch = False
    never_seen = False
    try:
        point = client.point.get(pid)
        if point.id != pid or point.of != mid:
            raise ValueError("point does not match journal machine")
        labels = getattr(point, "labels", None)
        if not isinstance(labels, dict) or labels.get("virtax_flow.fleet_cut") != report.cut_id:
            mismatch = True
            _note_point(report, pid, "cut_label_mismatch")
        else:
            report.point_set["verified"].append(pid)
        report.points[mid] = pid
        if not cleanup:
            return
        try:
            client.point.remove(pid)
        except ConflictError:
            # A concurrent removal is fine only if absence can be confirmed.
            client.point.get(pid)
            raise
    except MissingError:
        if pid in report.removed:
            if pid in invalid_removed:
                _note_point(report, pid, "cut_label_mismatch")
            elif pid in unverified_removed:
                _note_point(report, pid, "missing")
            else:
                report.point_set["verified"].append(pid)
            report.points.pop(mid, None)
            return
        _note_point(report, pid, "missing")
        if not cleanup and pid not in report.removed:
            report.errors.append(f"point {pid}: missing")
            return
        never_seen = True
    except Exception as error:
        errors = report.cleanup_errors if cleanup else report.errors
        errors.append(f"point {pid}: {error}")
        return
    report.points.pop(mid, None)
    if pid not in report.removed:
        report.removed.append(pid)
    if mismatch:
        invalid_removed.add(pid)
    if never_seen:
        unverified_removed.add(pid)


def recover_fleet_cut(
    client: Client,
    journal_path: str | os.PathLike[str],
    *,
    service: str | None = None,
    timeout: float | None = None,
    cleanup_points: bool = False,
) -> FleetRecoveryReport:
    """Reconcile the original guests and only the point IDs in a trusted journal."""
    started = time.monotonic()
    path = Path(journal_path)
    with _locked(path):
        data = _read(path)
        data.setdefault("cut_phase", data["phase"])
        data.setdefault("cut_pending", data.get("pending"))
        if service is None:
            service = data.get("service", "virtax-flow")
        budget = validate_options(service, timeout)
        bounded = _bounded(client, budget)
        report = FleetRecoveryReport(
            data["cut_id"], data["machines"], removed=data.get("removed", [])
        )
        invalid_removed: set[str] = set(data.get("removed_invalid", []))
        unverified_removed: set[str] = set(data.get("removed_unverified", []))

        write_errors: list[OSError] = []

        def save(phase: str, pending: str | None = None) -> None:
            recovery = dict(report.as_dict(), timestamp=time.time(), cleanup_points=cleanup_points)
            try:
                _write(
                    path, data, phase, recovery=recovery, removed=report.removed,
                    removed_invalid=sorted(invalid_removed),
                    removed_unverified=sorted(unverified_removed), pending=pending
                )
            except OSError as error:
                # The validated journal is in memory: a full disk must not block
                # idempotent release of the guests it names.
                write_errors.append(error)
                report.errors.append(f"journal write failed: {error}")

        # A crash can lose an acknowledgement; prepared is not the ownership oracle.
        for mid in report.machines:
            save("recovering", mid)
            _recover_guest(client, mid, service, budget, report)
        for mid, pid in data["points"].items():
            save("recovering", pid)
            _recover_point(
                bounded, mid, pid, cleanup_points, report, invalid_removed, unverified_removed
            )
        report.point_set["journaled"] = len(data["points"])
        report.point_set["verified"] = sorted(set(report.point_set["verified"]))
        report.point_set["certified"] = not report.point_set["issues"] and len(
            report.point_set["verified"]
        ) == len(data["points"])
        if not report.errors and report.cleanup_ok:
            report.status = "recovered"
        report.seconds = time.monotonic() - started
        save(report.status)
        if write_errors:
            report.status = "recovery-incomplete"
        return report
