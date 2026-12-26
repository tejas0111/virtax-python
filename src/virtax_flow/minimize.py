"""Delta-debug a failing step sequence over virtax points (ddmin).

`bisect` is binary search over checkpoints and assumes monotonic failure.
`minimize` handles **non-monotonic** failures caused by an interaction between
steps: it repeatedly forks the original running machine and re-runs smaller
subsets of steps, keeping only subsets that still reproduce the failure.

    from virtax_flow.minimize import minimize

    result = minimize(client, steps, ["health"], from_=machine.id)
    print(result.subset)        # 1-based step indices, e.g. (2, 5)
    print(result.format())

This trades extra step executions for generality: every probe boots a warm
fork of the starting point and runs only its candidate subset. It is
Zeller's ddmin applied to stateful virtax steps.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any

from . import models
from .bisect import Action, _check_text, _remove_disk_quietly, _run_action
from .errors import VirtaxError


@dataclass(frozen=True)
class Reduction:
    """One ddmin probe."""

    candidate: tuple[int, ...]
    reproduced: bool
    seconds: float
    branch: str
    text: str = ""
    kind: str = "target"

    def as_dict(self) -> dict[str, Any]:
        return {
            "candidate": list(self.candidate),
            "reproduced": self.reproduced,
            "kind": self.kind,
            "seconds": round(self.seconds, 6),
            "branch": self.branch,
            "text": self.text[:400],
        }


@dataclass
class MinimizeResult:
    """A minimal failing subset of the original steps."""

    subset: tuple[int, ...] = ()
    steps: int = 0
    probes: int = 0
    reproduced: bool = False
    budget_exhausted: bool = False
    seconds: float = 0.0
    history: tuple[Reduction, ...] = field(default_factory=tuple)
    status: str = "minimized"
    reason: str = ""
    cleanup_ok: bool = True
    cleanup_errors: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "subset": list(self.subset),
            "steps": self.steps,
            "probes": self.probes,
            "reproduced": self.reproduced,
            "budget_exhausted": self.budget_exhausted,
            "status": self.status,
            "reason": self.reason,
            "cleanup_ok": self.cleanup_ok,
            "cleanup_errors": list(self.cleanup_errors),
            "seconds": round(self.seconds, 6),
            "history": [item.as_dict() for item in self.history],
        }

    def format(self) -> str:
        lines = ["virtax minimize (ddmin)"]
        if not self.reproduced:
            detail = f": {self.reason}" if self.reason else ""
            lines.append(f"  result   failure did not reproduce on fresh forks{detail}")
        else:
            lines.append(
                f"  result   minimal failing subset: {list(self.subset)} "
                f"of {self.steps} steps"
            )
        lines.append(f"  budget   {self.probes} probes in {self.seconds:.3f}s")
        if self.budget_exhausted:
            lines.append("  note     probe budget exhausted; subset may not be minimal")
        if not self.cleanup_ok:
            lines.append("  cleanup  FAIL  " + "; ".join(self.cleanup_errors))
        return "\n".join(lines)


def minimize(
    client,
    steps: Sequence[Action],
    check: Action,
    *,
    from_: str | models.Machine | None = None,
    timeout: float | None = None,
    max_probes: int = 100,
    on_probe: Callable[[Reduction], None] | None = None,
    steps_out: list[Action] | None = None,
) -> MinimizeResult:
    """Find a small failing subset of ``steps`` using warm forks of the start.

    ``from_`` is a running machine whose state is copied for each probe. Both
    the full sequence (must reach the target check failure) and the empty
    sequence (check must pass) are checked first; a probe whose steps fail
    before the check is an ``invalid`` candidate, never a reproduction.
    ``max_probes`` bounds every probe including the two baselines, so it must
    be at least 2.
    """
    steps = list(steps)
    if not steps:
        raise ValueError("give at least one step")
    if from_ is None:
        raise ValueError("give from_ (a running machine)")
    if max_probes < 2:
        raise ValueError("max_probes must be at least 2 (the two baseline probes)")
    base = from_.id if isinstance(from_, models.Machine) else from_
    begun = time.monotonic()
    history: list[Reduction] = []
    cleanup_errors: list[str] = []
    all_steps = tuple(range(1, len(steps) + 1))

    def probe(candidate: Sequence[int]) -> str:
        """Return ``pass``, ``target`` or ``invalid`` for a candidate subset.

        ``invalid`` means a step command failed before the health check ran
        (for example a removed prerequisite); it never counts as reproduction.
        """
        branch = client.machine.fork(base, name="ddmin-probe", timeout=timeout)
        started = time.monotonic()
        kind = "pass"
        text = ""
        try:
            for index in candidate:
                outcome = _run_action(client, branch, steps[index - 1], timeout)
                if hasattr(outcome, "ok") and not outcome.ok:
                    kind = "invalid"
                    text = _check_text(outcome).strip()
                    break
            if kind == "pass":
                outcome = _run_action(client, branch, check, timeout)
                ok = bool(getattr(outcome, "ok", outcome))
                kind = "pass" if ok else "target"
                text = _check_text(outcome).strip()
        finally:
            seconds = time.monotonic() - started
            with suppress(VirtaxError):
                client.machine.stop(branch.id)
            with suppress(VirtaxError):
                client.machine.until(branch.id, "stopped", timeout=60)
            try:
                removed = client.machine.remove(branch.id, disks="none")
            except VirtaxError as error:
                cleanup_errors.append(f"machine {branch.id}: {error}")
            else:
                # fork attaches independent copies of every point disk.
                for disk in reversed(removed.left):
                    try:
                        _remove_disk_quietly(client, disk)
                    except VirtaxError as error:
                        cleanup_errors.append(f"disk {disk}: {error}")
        entry = Reduction(
            candidate=tuple(candidate), reproduced=kind == "target", seconds=seconds,
            branch=branch.id, text=text, kind=kind,
        )
        history.append(entry)
        if on_probe is not None:
            on_probe(entry)
        return kind

    def finish(
        subset: Sequence[int],
        reproduced: bool,
        exhausted: bool = False,
        *,
        status: str = "minimized",
        reason: str = "",
    ) -> MinimizeResult:
        if steps_out is not None and reproduced:
            steps_out.clear()
            steps_out.extend(steps[index - 1] for index in subset)
        if exhausted:
            status = "budget-exhausted"
        return MinimizeResult(
            subset=tuple(subset), steps=len(steps), probes=len(history),
            reproduced=reproduced, budget_exhausted=exhausted,
            seconds=time.monotonic() - begun, history=tuple(history),
            status=status, reason=reason,
            cleanup_ok=not cleanup_errors, cleanup_errors=tuple(cleanup_errors),
        )

    full = probe(all_steps)
    if full != "target":
        reason = (
            "the full step sequence failed before the check (invalid baseline)"
            if full == "invalid"
            else "the full step sequence passed the check"
        )
        return finish(
            (), False,
            status="invalid-baseline" if full == "invalid" else "not-reproduced",
            reason=reason,
        )
    empty = probe(())
    if empty != "pass":
        return finish(
            (), False, status="empty-baseline-failed",
            reason="the check fails even with no steps applied",
        )

    current = list(all_steps)
    if len(history) >= max_probes:
        return finish(current, True, exhausted=True)
    granularity = 2
    while len(history) < max_probes:
        size = max(1, (len(current) + granularity - 1) // granularity)
        chunks = [current[i:i + size] for i in range(0, len(current), size)]
        reduced = False
        for chunk in chunks:
            if len(history) >= max_probes:
                return finish(current, True, exhausted=True)
            candidate = [item for item in current if item not in set(chunk)]
            if not candidate:
                continue
            if probe(candidate) == "target":
                current = candidate
                granularity = max(2, granularity - 1)
                reduced = True
                break
        if reduced:
            continue
        if granularity >= len(current):
            break
        granularity = min(len(current), granularity * 2)
    return finish(current, True, exhausted=len(history) >= max_probes)
