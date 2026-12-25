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
from .bisect import Action, _check_text, _run_action
from .errors import VirtaxError


@dataclass(frozen=True)
class Reduction:
    """One ddmin probe."""

    candidate: tuple[int, ...]
    reproduced: bool
    seconds: float
    branch: str
    text: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "candidate": list(self.candidate),
            "reproduced": self.reproduced,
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

    def as_dict(self) -> dict[str, Any]:
        return {
            "subset": list(self.subset),
            "steps": self.steps,
            "probes": self.probes,
            "reproduced": self.reproduced,
            "budget_exhausted": self.budget_exhausted,
            "seconds": round(self.seconds, 6),
            "history": [item.as_dict() for item in self.history],
        }

    def format(self) -> str:
        lines = ["virtax minimize (ddmin)"]
        if not self.reproduced:
            lines.append("  result   failure did not reproduce on fresh forks")
        else:
            lines.append(
                f"  result   minimal failing subset: {list(self.subset)} "
                f"of {self.steps} steps"
            )
        lines.append(f"  budget   {self.probes} probes in {self.seconds:.3f}s")
        if self.budget_exhausted:
            lines.append("  note     probe budget exhausted; subset may not be minimal")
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
    the full sequence (must fail) and the empty sequence (must pass) are
    checked first. ``max_probes`` bounds the number of candidate forks.
    """
    steps = list(steps)
    if not steps:
        raise ValueError("give at least one step")
    if from_ is None:
        raise ValueError("give from_ (a running machine)")
    base = from_.id if isinstance(from_, models.Machine) else from_
    begun = time.monotonic()
    history: list[Reduction] = []
    all_steps = tuple(range(1, len(steps) + 1))

    def probe(candidate: Sequence[int]) -> bool:
        """Return True if ``check`` fails after running the candidate steps."""
        branch = client.machine.fork(base, name="ddmin-probe", timeout=timeout)
        started = time.monotonic()
        ok = True
        text = ""
        try:
            for index in candidate:
                outcome = _run_action(client, branch, steps[index - 1], timeout)
                if hasattr(outcome, "ok") and not outcome.ok:
                    ok = False
                    text = _check_text(outcome).strip()
                    break
            if ok:
                outcome = _run_action(client, branch, check, timeout)
                ok = bool(getattr(outcome, "ok", outcome))
                text = _check_text(outcome).strip()
        finally:
            seconds = time.monotonic() - started
            with suppress(VirtaxError):
                client.machine.stop(branch.id)
            with suppress(VirtaxError):
                client.machine.until(branch.id, "stopped", timeout=5)
            with suppress(VirtaxError):
                client.machine.remove(branch.id, disks="all")
        entry = Reduction(
            candidate=tuple(candidate), reproduced=not ok, seconds=seconds,
            branch=branch.id, text=text,
        )
        history.append(entry)
        if on_probe is not None:
            on_probe(entry)
        return not ok  # True means the failure reproduced

    def finish(subset: Sequence[int], reproduced: bool, exhausted: bool = False) -> MinimizeResult:
        if steps_out is not None and reproduced:
            steps_out.clear()
            steps_out.extend(steps[index - 1] for index in subset)
        return MinimizeResult(
            subset=tuple(subset), steps=len(steps), probes=len(history),
            reproduced=reproduced, budget_exhausted=exhausted,
            seconds=time.monotonic() - begun, history=tuple(history),
        )

    if not probe(all_steps):
        return finish((), False)
    if probe(()):
        return finish((), False)

    current = list(all_steps)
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
            if probe(candidate):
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
