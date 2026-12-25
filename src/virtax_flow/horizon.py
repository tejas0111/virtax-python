"""Rollback Horizon: is the old application still correct after each forward step?

A green migration and a working code rollback are not enough: the new binary
may write data the old one silently ignores. ``rollback_horizon`` forks a
private forward runner, takes a boundary point after every completed step, and
on disposable children checks:

* **control** — the *new* reader still accepts the state (a failing control
  makes attribution inconclusive);
* **rollback** — apply the downgrade recipe (and any per-step ``undo`` actions
  in reverse), then run the *old* reader.

It scans every boundary rather than binary searching, because compatibility
can fail and later return (for example after a backfill). The report gives the
longest contiguous guaranteed prefix, every later passing island, the first
rollback failure and its recovery boundary. The seed machine is never mutated
and every runner, child, point, disk copy and boundary point is released.
"""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import models
from .actions import evaluate_invariant, run_action, validate_action, validate_invariant
from .bisect import _cleanup, _remove_disk_quietly, _resume
from .errors import VirtaxError


@dataclass(frozen=True)
class HorizonStep:
    id: str
    actions: tuple[dict[str, Any], ...]
    undo: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class Boundary:
    index: int
    step: str
    control: str  # "pass" | "fail" | "invalid"
    rollback: str  # "pass" | "fail" | "invalid"
    control_text: str = ""
    rollback_text: str = ""
    seconds: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "step": self.step,
            "control": self.control,
            "rollback": self.rollback,
            "control_text": self.control_text[:400],
            "rollback_text": self.rollback_text[:400],
            "seconds": round(self.seconds, 6),
        }


@dataclass
class HorizonReport:
    status: str
    boundaries: tuple[Boundary, ...] = field(default_factory=tuple)
    guaranteed_prefix: int = -1
    first_rollback_failure: int | None = None
    recovery_boundary: int | None = None
    passing_islands: tuple[int, ...] = field(default_factory=tuple)
    forward_failure: dict[str, Any] | None = None
    steps: int = 0
    seconds: float = 0.0
    cleanup_ok: bool = True
    cleanup_errors: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "boundaries": [boundary.as_dict() for boundary in self.boundaries],
            "guaranteed_prefix": self.guaranteed_prefix,
            "first_rollback_failure": self.first_rollback_failure,
            "recovery_boundary": self.recovery_boundary,
            "passing_islands": list(self.passing_islands),
            "forward_failure": self.forward_failure,
            "steps": self.steps,
            "seconds": round(self.seconds, 6),
            "cleanup_ok": self.cleanup_ok,
            "cleanup_errors": list(self.cleanup_errors),
        }

    def format(self) -> str:
        lines = ["virtax horizon (rollback compatibility)"]
        lines.append(f"  result   {self.status}")
        for boundary in self.boundaries:
            label = boundary.step or "baseline"
            line = (
                f"  {boundary.index:>3}  {label:<14} "
                f"new={boundary.control:<7} old={boundary.rollback:<7}"
            )
            if boundary.rollback_text:
                line += "  " + boundary.rollback_text.splitlines()[0][:110]
            lines.append(line)
        if self.first_rollback_failure is not None:
            lines.append(
                f"  window   guaranteed through boundary {self.guaranteed_prefix}; "
                f"rollback breaks at {self.first_rollback_failure}"
            )
        if self.passing_islands:
            lines.append(
                f"  islands  compatibility returns at {list(self.passing_islands)}"
            )
        if self.forward_failure is not None:
            lines.append(
                f"  forward  step {self.forward_failure.get('step')!r} failed: "
                f"{str(self.forward_failure.get('detail', ''))[:120]}"
            )
        if not self.cleanup_ok:
            lines.append("  cleanup  FAIL  " + "; ".join(self.cleanup_errors))
        return "\n".join(lines)


def _parse_steps(steps: Sequence[Mapping[str, Any]]) -> list[HorizonStep]:
    if not steps:
        raise ValueError("give at least one forward step")
    parsed: list[HorizonStep] = []
    seen: set[str] = set()
    for number, raw in enumerate(steps, 1):
        if not isinstance(raw, Mapping):
            raise ValueError(f"step {number} must be an object")
        step_id = str(raw.get("id") or f"step-{number}")
        if step_id in seen:
            raise ValueError(f"step id {step_id!r} must be unique")
        seen.add(step_id)
        do_raw = raw.get("do")
        if not isinstance(do_raw, list) or not do_raw:
            raise ValueError(f"step {step_id!r} needs a non-empty 'do' action list")
        do = tuple(validate_action(action, f"{step_id}.do") for action in do_raw)
        undo_raw = raw.get("undo", [])
        if not isinstance(undo_raw, list):
            raise ValueError(f"step {step_id!r} undo must be a list of actions")
        undo = tuple(validate_action(action, f"{step_id}.undo") for action in undo_raw)
        parsed.append(HorizonStep(id=step_id, actions=do, undo=undo))
    return parsed


def _parse_actions(actions: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [validate_action(action, "downgrade") for action in actions]


def _cleanup_child(client, machine_id: str, copies: list[str], errors: list[str]) -> None:
    if not _cleanup(client, machine_id, disks="none"):
        errors.append(f"machine {machine_id} still present")
        return
    for copy_id in reversed(copies):
        for attempt in range(2):
            try:
                _remove_disk_quietly(client, copy_id)
                break
            except VirtaxError:
                if attempt == 1:
                    errors.append(f"disk {copy_id} still present")


def _cleanup_point(client, point_id: str, errors: list[str]) -> None:
    try:
        client.point.remove(point_id)
    except VirtaxError as error:
        if getattr(error, "code", None) not in ("no-such-point", "missing"):
            errors.append(f"point {point_id}: {error}")


def rollback_horizon(
    client,
    steps: Sequence[Mapping[str, Any]],
    *,
    new_reader: Mapping[str, Any],
    old_reader: Mapping[str, Any],
    from_: str | models.Machine,
    downgrade: Sequence[Mapping[str, Any]] = (),
    timeout: float | None = None,
) -> HorizonReport:
    """Scan every forward boundary for old-reader compatibility after rollback."""
    parsed = _parse_steps(steps)
    validate_invariant(new_reader)
    validate_invariant(old_reader)
    downgrade_actions = _parse_actions(downgrade)

    begun = time.monotonic()
    errors: list[str] = []
    source = from_.id if isinstance(from_, models.Machine) else str(from_)
    owned_root = False
    if source.startswith("pnt_"):
        root_id = source
        root_point = client.point.get(root_id)
    else:
        root_point = client.machine.capture(
            source, name="horizon-root", wait=True, timeout=timeout
        )
        root_id = root_point.id
        owned_root = True

    runner = None
    runner_copies: list[str] = []
    boundaries: list[Boundary] = []
    forward_failure: dict[str, Any] | None = None

    def check_boundary(index: int, label: str, applied: list[HorizonStep]) -> Boundary:
        assert runner is not None
        started = time.monotonic()
        point = client.machine.capture(
            runner.id, name=f"horizon-b{index}", wait=True, timeout=timeout
        )
        control = "invalid"
        control_text = ""
        rollback = "invalid"
        rollback_text = ""
        try:
            control_copies: list[str] = []
            control_child = None
            try:
                control_child = _resume(
                    client, point, f"horizon-control-{index}", timeout, control_copies
                )
                ok, control_text = evaluate_invariant(
                    client, control_child.id, new_reader, timeout
                )
                control = "pass" if ok else "fail"
            finally:
                if control_child is not None:
                    _cleanup_child(client, control_child.id, control_copies, errors)
            rollback_copies: list[str] = []
            rollback_child = None
            try:
                rollback_child = _resume(
                    client, point, f"horizon-rollback-{index}", timeout, rollback_copies
                )
                valid = True
                for step in reversed(applied):
                    for action in step.undo:
                        ok, detail = run_action(
                            client, rollback_child.id, action, timeout
                        )
                        if not ok:
                            valid = False
                            rollback_text = f"undo {step.id}: {detail}"
                            break
                    if not valid:
                        break
                if valid:
                    for action in downgrade_actions:
                        ok, detail = run_action(
                            client, rollback_child.id, action, timeout
                        )
                        if not ok:
                            valid = False
                            rollback_text = f"downgrade: {detail}"
                            break
                if valid:
                    ok, rollback_text = evaluate_invariant(
                        client, rollback_child.id, old_reader, timeout
                    )
                    rollback = "pass" if ok else "fail"
            finally:
                if rollback_child is not None:
                    _cleanup_child(
                        client, rollback_child.id, rollback_copies, errors
                    )
        finally:
            _cleanup_point(client, point.id, errors)
        return Boundary(
            index=index,
            step=label,
            control=control,
            rollback=rollback,
            control_text=control_text,
            rollback_text=rollback_text,
            seconds=time.monotonic() - started,
        )

    try:
        runner = _resume(client, root_point, "horizon-runner", timeout, runner_copies)
        boundaries.append(check_boundary(0, "", []))
        applied: list[HorizonStep] = []
        for index, step in enumerate(parsed, 1):
            failed = False
            for action in step.actions:
                ok, detail = run_action(client, runner.id, action, timeout)
                if not ok:
                    forward_failure = {
                        "index": index - 1,
                        "step": step.id,
                        "detail": detail[:400],
                    }
                    failed = True
                    break
            if failed:
                break
            applied.append(step)
            boundaries.append(check_boundary(index, step.id, list(applied)))
    finally:
        if runner is not None:
            _cleanup_child(client, runner.id, runner_copies, errors)
        if owned_root:
            _cleanup_point(client, root_id, errors)

    control_bad = any(boundary.control != "pass" for boundary in boundaries)
    rollback_invalid = any(boundary.rollback == "invalid" for boundary in boundaries)
    first_failure: int | None = None
    for boundary in boundaries:
        if boundary.control == "pass" and boundary.rollback == "fail":
            first_failure = boundary.index
            break
    guaranteed = -1
    for boundary in boundaries:
        if boundary.control == "pass" and boundary.rollback == "pass":
            guaranteed = boundary.index
        else:
            break
    islands: list[int] = []
    if first_failure is not None:
        for boundary in boundaries:
            if (
                boundary.index > first_failure
                and boundary.control == "pass"
                and boundary.rollback == "pass"
            ):
                islands.append(boundary.index)
    recovery = islands[0] if islands else None

    if forward_failure is not None:
        status = "forward-failure"
    elif control_bad:
        status = "inconclusive"
    elif rollback_invalid:
        status = "rollback-failure"
    elif first_failure is not None:
        status = "rollback-window"
    else:
        status = "safe"

    return HorizonReport(
        status=status,
        boundaries=tuple(boundaries),
        guaranteed_prefix=guaranteed,
        first_rollback_failure=first_failure,
        recovery_boundary=recovery,
        passing_islands=tuple(islands),
        forward_failure=forward_failure,
        steps=len(parsed),
        seconds=time.monotonic() - begun,
        cleanup_ok=not errors,
        cleanup_errors=tuple(errors),
    )


__all__ = ["Boundary", "HorizonReport", "HorizonStep", "rollback_horizon"]
