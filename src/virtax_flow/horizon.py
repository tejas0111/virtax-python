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
from .actions import (
    EvidenceMissing,
    _expected_ids,
    evaluate_invariant,
    run_action,
    snapshot_invariant,
    validate_action,
    validate_invariant,
)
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
    rollback_error_kind: str = ""
    seconds: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "step": self.step,
            "control": self.control,
            "rollback": self.rollback,
            "control_text": self.control_text[:400],
            "rollback_text": self.rollback_text[:400],
            "rollback_error_kind": self.rollback_error_kind,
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
    warnings: tuple[str, ...] = ()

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
            "warnings": list(self.warnings),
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
        lines.extend(f"  warning  {warning}" for warning in self.warnings)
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
    if isinstance(actions, (str, bytes)) or not isinstance(actions, Sequence):
        raise ValueError("downgrade must be a list of actions")
    return [validate_action(action, "downgrade") for action in actions]


def validate_horizon_spec(
    steps: Sequence[Mapping[str, Any]],
    new_reader: Mapping[str, Any],
    old_reader: Mapping[str, Any],
    downgrade: Sequence[Mapping[str, Any]] = (),
) -> tuple[list[HorizonStep], list[dict[str, Any]]]:
    """Validate and normalize the scenario without touching a cluster."""
    parsed = _parse_steps(steps)
    validate_invariant(new_reader)
    validate_invariant(old_reader)
    return parsed, _parse_actions(downgrade)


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


def _ledger_paths(reader: Mapping[str, Any]) -> set[str]:
    if "lines_present" in reader:
        return {reader["lines_present"]["list"]}
    return {
        path
        for key in ("all", "any")
        for child in reader.get(key, [])
        for path in _ledger_paths(child)
    }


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
    parsed, downgrade_actions = validate_horizon_spec(steps, new_reader, old_reader, downgrade)

    begun = time.monotonic()
    errors: list[str] = []
    source = from_.id if isinstance(from_, models.Machine) else str(from_)
    owned_root = False
    if source.startswith("pnt_"):
        root_id = source
        root_point = client.point.ready(root_id, timeout=60.0 if timeout is None else timeout, strict=True)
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

    ledger_paths = sorted(_ledger_paths(old_reader))
    cumulative: dict[str, set[str]] = {}
    observation_error: str | None = None

    def observe_ledgers() -> None:
        nonlocal observation_error
        assert runner is not None
        for path in ledger_paths:
            try:
                ids = _expected_ids(client, runner.id, {"list": path})
            except EvidenceMissing:
                # An absent ledger is distinct from a successfully read empty one.
                continue
            except (VirtaxError, ValueError) as error:
                # Later reads cannot reconstruct IDs lost during an RPC outage.
                observation_error = f"{path}: {error}"
            else:
                cumulative.setdefault(path, set()).update(ids)

    def check_boundary(index: int, label: str, applied: list[HorizonStep]) -> Boundary:
        assert runner is not None
        started = time.monotonic()
        observe_ledgers()
        point = client.machine.capture(
            runner.id, name=f"horizon-b{index}", wait=True, timeout=timeout
        )
        control = "invalid"
        control_text = ""
        rollback = "invalid"
        rollback_text = ""
        rollback_error_kind = ""
        try:
            control_copies: list[str] = []
            control_child = None
            try:
                control_child = _resume(
                    client, point, f"horizon-control-{index}", timeout, control_copies
                )
                try:
                    ok, control_text = evaluate_invariant(
                        client, control_child.id, new_reader, timeout
                    )
                except (EvidenceMissing, VirtaxError, ValueError) as error:
                    control = "invalid"
                    control_text = f"control unavailable: {error}"
                else:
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
                try:
                    if observation_error is not None:
                        raise EvidenceMissing(observation_error)
                    frozen_reader = snapshot_invariant(
                        client, rollback_child.id, old_reader, timeout, cumulative=cumulative
                    )
                except (EvidenceMissing, VirtaxError, ValueError) as error:
                    rollback_error_kind = "unavailable"
                    rollback_text = f"rollback expectations unavailable: {error}"
                else:
                    recipe = [
                        (f"undo {step.id}", action)
                        for step in reversed(applied)
                        for action in step.undo
                    ]
                    recipe.extend(("downgrade", action) for action in downgrade_actions)
                    for phase, action in recipe:
                        ok, detail = run_action(client, rollback_child.id, action, timeout)
                        if not ok:
                            rollback_error_kind = "action"
                            rollback_text = f"{phase}: {detail}"
                            break
                    else:
                        try:
                            ok, rollback_text = evaluate_invariant(
                                client, rollback_child.id, frozen_reader, timeout
                            )
                        except (EvidenceMissing, VirtaxError, ValueError) as error:
                            rollback_error_kind = "unavailable"
                            rollback_text = f"rollback reader unavailable: {error}"
                        else:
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
            rollback_error_kind=rollback_error_kind,
            seconds=time.monotonic() - started,
        )

    try:
        runner = _resume(client, root_point, "horizon-runner", timeout, runner_copies)
        boundaries.append(check_boundary(0, "", []))
        applied: list[HorizonStep] = []
        for index, step in enumerate(parsed, 1):
            observe_ledgers()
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
    rollback_errors = {boundary.rollback_error_kind for boundary in boundaries}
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
    elif control_bad or "unavailable" in rollback_errors:
        status = "inconclusive"
    elif "action" in rollback_errors:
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
        warnings=(
            "using a machine source; mutating before-capture hooks can change the seed; "
            "prefer a ready point",
        ) if owned_root else (),
    )


__all__ = ["Boundary", "HorizonReport", "HorizonStep", "rollback_horizon", "validate_horizon_spec"]
