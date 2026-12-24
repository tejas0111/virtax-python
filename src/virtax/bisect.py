"""Checkpointed delta debugging for running virtax machines.

Find the first step that broke a working machine without re-running the prefix:

    from virtax.bisect import bisect

    result = bisect(
        client,
        from_=machine.id,
        steps=[
            ["sh", "-c", "echo v1 > /etc/app.conf"],
            ["sh", "-c", "echo v2 > /etc/app.conf"],
            ["sh", "-c", "echo bad > /etc/broken"],
        ],
        check=["sh", "-c", "cat /etc/broken"],   # exit 0 means broken
    )
    print(result.first_bad, result.culprit)      # 3, ['sh', '-c', ...]

Every step is executed **once**. Each step's resulting state is held as a
virtax point (memory included); the check then runs on a warm fork resumed
from a point. Binary search over the checkpoint chain locates the first bad
step in at most ``ceil(log2(n)) + 2`` checks, instead of re-executing prefixes
from a cold machine ``1 + 2 + ... + n`` times.

Because points freeze running memory, this works for stateful workflows whose
steps cannot be repeated or inspected in place - migrations, config changes,
package installs, rewrites of an in-memory cache. It is a workflow only a
point-based hypervisor makes cheap.
"""

from __future__ import annotations

import inspect
import time
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from . import models
from .errors import VirtaxError

Action = Sequence[str] | str | Callable[..., Any]
Command = Sequence[str]


@dataclass(frozen=True)
class Probe:
    """One health check against a warm fork of a checkpoint."""

    at: int
    ok: bool
    seconds: float
    branch: str
    text: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "at": self.at,
            "ok": self.ok,
            "seconds": round(self.seconds, 6),
            "branch": self.branch,
            "text": self.text[:400],
        }


@dataclass
class BisectResult:
    """The outcome of a checkpointed bisect, with its exact work accounting."""

    first_bad: int | None
    reproduced: bool
    culprit: Any = None
    probes: tuple[Probe, ...] = ()
    checkpoints: tuple[models.Point, ...] = ()
    steps: int = 0
    checks_run: int = 0
    naive_replay_steps: int = 0
    seconds: float = 0.0
    initial_bad: bool = False
    error: str | None = None

    @property
    def found(self) -> bool:
        return self.first_bad is not None and self.first_bad > 0

    @property
    def probe_order(self) -> tuple[int, ...]:
        return tuple(probe.at for probe in self.probes)

    def as_dict(self) -> dict[str, Any]:
        culprit = self.culprit
        if not isinstance(culprit, (str, bytes)) and isinstance(culprit, Sequence):
            culprit = list(culprit)
        elif callable(culprit):
            culprit = getattr(culprit, "__name__", repr(culprit))
        return {
            "first_bad": self.first_bad,
            "reproduced": self.reproduced,
            "initial_bad": self.initial_bad,
            "culprit": culprit,
            "steps": self.steps,
            "checks_run": self.checks_run,
            "naive_replay_steps": self.naive_replay_steps,
            "seconds": round(self.seconds, 6),
            "probe_order": list(self.probe_order),
            "probes": [probe.as_dict() for probe in self.probes],
            "checkpoints": [point.id for point in self.checkpoints],
            "error": self.error,
        }

    def format(self) -> str:
        """A readable waterfall of the probes and the work saved."""
        lines = ["virtax bisect"]
        if self.error:
            lines.append(f"  error    {self.error}")
            return "\n".join(lines)
        if not self.reproduced:
            lines.append(f"  result   no reproduction (the check passed after all {self.steps} steps)")
        elif self.first_bad == 0:
            lines.append("  result   initial state already fails the check (step 0)")
        else:
            culprit = self.culprit
            if not isinstance(culprit, (str, bytes)) and isinstance(culprit, Sequence):
                culprit = " ".join(str(part) for part in culprit)
            elif callable(culprit):
                culprit = getattr(culprit, "__name__", repr(culprit))
            lines.append(f"  result   first bad step: {self.first_bad} of {self.steps}")
            lines.append(f"  culprit  {culprit}")
        lines.append(f"  budget   {self.steps} steps executed once, {self.checks_run} checks")
        lines.append(f"  vs replay of prefixes: {self.naive_replay_steps} step executions")
        for probe in self.probes:
            mark = "PASS" if probe.ok else "FAIL"
            lines.append(
                f"  point {probe.at:>2}  {mark}  {probe.seconds:.3f}s  "
                f"{probe.branch}  {probe.text.strip()[:60]}"
            )
        return "\n".join(lines)


def _labels(label: str, index: int) -> dict[str, str]:
    """Provenance written onto each captured point, visible on a real cluster."""
    return {"virtax.bisect.run": label, "virtax.bisect.step": str(index)}


def _command(action: Action) -> Command:
    if isinstance(action, str):
        return ["sh", "-c", action]
    if callable(action):
        raise TypeError("a callable action is run directly, not as a command")
    return list(action)


def _check_text(result: Any) -> str:
    text = getattr(result, "text", None)
    if text is not None:
        return str(text)
    errors = getattr(result, "error_text", "")
    if errors:
        return str(errors)
    return str(result) if result is not None else ""


def _cleanup(client, machine: str) -> None:
    with suppress(VirtaxError):
        client.machine.stop(machine)
    with suppress(VirtaxError):
        client.machine.until(machine, "stopped", timeout=5)
    with suppress(VirtaxError):
        client.machine.remove(machine, disks="all")


async def _acleanup(client, machine: str) -> None:
    with suppress(VirtaxError):
        await client.machine.stop(machine)
    with suppress(VirtaxError):
        await client.machine.until(machine, "stopped", timeout=5)
    with suppress(VirtaxError):
        await client.machine.remove(machine, disks="all")


def _resume(client, point: models.Point, name: str, timeout: float | None) -> models.Machine:
    """Start a machine from a point: the SDK copies the point's boot disk."""
    return client.machine.create(
        point=point.id, name=name, wait=True, timeout=timeout
    )


async def _aresume(
    client, point: models.Point, name: str, timeout: float | None
) -> models.Machine:
    return await client.machine.create(
        point=point.id, name=name, wait=True, timeout=timeout
    )


def _run_action(client, branch: models.Machine, action: Action, timeout: float | None):
    if callable(action):
        return action(branch)
    return client.machine.exec(branch.id, _command(action), timeout=timeout)


async def _arun_action(client, branch: models.Machine, action: Action, timeout: float | None):
    if callable(action):
        outcome = action(branch)
        return await outcome if inspect.isawaitable(outcome) else outcome
    return await client.machine.exec(branch.id, _command(action), timeout=timeout)


def bisect(
    client,
    steps: Sequence[Action],
    check: Action,
    *,
    from_: str | models.Machine | None = None,
    image: str | None = None,
    name: str | None = None,
    timeout: float | None = None,
    keep_points: bool = False,
    on_probe: Callable[[Probe], None] | None = None,
) -> BisectResult:
    """Find the first step in ``steps`` that makes ``check`` fail.

    ``from_`` is a running machine to start from; alternatively ``image``
    creates a temporary boot machine. ``steps`` are commands (a word list or a
    shell string) or callables taking the branch machine. ``check`` is a
    command whose exit code is the predicate, or a callable returning a truthy
    value for "passes". A command ``check`` is inverted from ``steps`` by
    convention: pass means exit code 0, fail means non-zero.

    All temporary branches are removed, and the checkpoint chain is removed
    unless ``keep_points=True``. ``on_probe(probe)`` is called as each health
    check finishes, so callers can draw the search live.
    """
    steps = list(steps)
    if not steps:
        raise ValueError("give at least one step")
    if from_ is None and image is None:
        raise ValueError("give from_ (a running machine) or image=")
    begun = time.monotonic()
    points: list[models.Point] = []
    probes: list[Probe] = []
    owns_base = from_ is None
    base: str | None = None
    label = name or "bisect"

    def probe(at: int, branch: models.Machine, ok: bool, text: str, seconds: float) -> None:
        entry = Probe(at=at, ok=ok, seconds=seconds, branch=branch.id, text=text)
        probes.append(entry)
        if on_probe is not None:
            on_probe(entry)

    try:
        if owns_base:
            assert image is not None
            boot = client.image.oci(image)
            base_machine = client.machine.create(boot.id, name=f"{label}-base", wait=True, timeout=timeout)
            base = base_machine.id
        else:
            base = from_.id if isinstance(from_, models.Machine) else from_

        points.append(
            client.machine.capture(
                base, name=f"{label}-0", labels=_labels(label, 0),
                wait=True, timeout=timeout,
            )
        )

        # Execute each step exactly once, saving the resulting state as a point.
        for index, action in enumerate(steps, 1):
            branch = _resume(client, points[-1], f"{label}-step-{index}", timeout)
            try:
                outcome = _run_action(client, branch, action, timeout)
                if hasattr(outcome, "ok") and not outcome.ok:
                    raise RuntimeError(f"step {index} failed: {_check_text(outcome).strip()[:200]}")
            finally:
                points.append(
                    client.machine.capture(
                        branch.id, name=f"{label}-{index}",
                        labels=_labels(label, index), wait=True, timeout=timeout,
                    )
                )
                _cleanup(client, branch.id)

        def check_point(at: int) -> bool:
            branch = _resume(client, points[at], f"{label}-check-{at}", timeout)
            started = time.monotonic()
            try:
                outcome = _run_action(client, branch, check, timeout)
                ok = bool(getattr(outcome, "ok", outcome))
                text = _check_text(outcome)
            finally:
                seconds = time.monotonic() - started
                _cleanup(client, branch.id)
            probe(at, branch, ok, text, seconds)
            return ok

        n = len(steps)
        final_ok = check_point(n)
        if final_ok:
            return BisectResult(
                first_bad=None,
                reproduced=False,
                probes=tuple(probes),
                checkpoints=tuple(points),
                steps=n,
                checks_run=len(probes),
                naive_replay_steps=n * (n + 1) // 2,
                seconds=time.monotonic() - begun,
            )
        first_ok = check_point(0)
        if not first_ok:
            return BisectResult(
                first_bad=0,
                reproduced=True,
                initial_bad=True,
                probes=tuple(probes),
                checkpoints=tuple(points),
                steps=n,
                checks_run=len(probes),
                naive_replay_steps=n * (n + 1) // 2,
                seconds=time.monotonic() - begun,
            )

        lo, hi = 0, n
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if check_point(mid):
                lo = mid
            else:
                hi = mid
        return BisectResult(
            first_bad=hi,
            reproduced=True,
            culprit=steps[hi - 1],
            probes=tuple(probes),
            checkpoints=tuple(points),
            steps=n,
            checks_run=len(probes),
            naive_replay_steps=n * (n + 1) // 2,
            seconds=time.monotonic() - begun,
        )
    except Exception as error:
        return BisectResult(
            first_bad=None,
            reproduced=False,
            probes=tuple(probes),
            checkpoints=tuple(points),
            steps=len(steps),
            checks_run=len(probes),
            naive_replay_steps=len(steps) * (len(steps) + 1) // 2,
            seconds=time.monotonic() - begun,
            error=f"{type(error).__name__}: {error}",
        )
    finally:
        if owns_base and base is not None:
            _cleanup(client, base)
        if not keep_points:
            for point in reversed(points):
                with suppress(VirtaxError):
                    client.point.remove(point.id)


async def abisect(
    client,
    steps: Sequence[Action],
    check: Action,
    *,
    from_: str | models.Machine | None = None,
    image: str | None = None,
    name: str | None = None,
    timeout: float | None = None,
    keep_points: bool = False,
    on_probe: Callable[[Probe], None] | None = None,
) -> BisectResult:
    """The async form of :func:`bisect`."""
    steps = list(steps)
    if not steps:
        raise ValueError("give at least one step")
    if from_ is None and image is None:
        raise ValueError("give from_ (a running machine) or image=")
    begun = time.monotonic()
    points: list[models.Point] = []
    probes: list[Probe] = []
    owns_base = from_ is None
    base: str | None = None
    label = name or "bisect"

    def probe(at: int, branch: models.Machine, ok: bool, text: str, seconds: float) -> None:
        entry = Probe(at=at, ok=ok, seconds=seconds, branch=branch.id, text=text)
        probes.append(entry)
        if on_probe is not None:
            on_probe(entry)

    def result(**kwargs) -> BisectResult:
        return BisectResult(
            probes=tuple(probes),
            checkpoints=tuple(points),
            steps=len(steps),
            checks_run=len(probes),
            naive_replay_steps=len(steps) * (len(steps) + 1) // 2,
            seconds=time.monotonic() - begun,
            **kwargs,
        )

    try:
        if owns_base:
            assert image is not None
            boot = await client.image.oci(image)
            base_machine = await client.machine.create(
                boot.id, name=f"{label}-base", wait=True, timeout=timeout
            )
            base = base_machine.id
        else:
            base = from_.id if isinstance(from_, models.Machine) else from_

        points.append(
            await client.machine.capture(
                base, name=f"{label}-0", labels=_labels(label, 0),
                wait=True, timeout=timeout,
            )
        )
        for index, action in enumerate(steps, 1):
            branch = await _aresume(client, points[-1], f"{label}-step-{index}", timeout)
            try:
                outcome = await _arun_action(client, branch, action, timeout)
                if hasattr(outcome, "ok") and not outcome.ok:
                    raise RuntimeError(f"step {index} failed: {_check_text(outcome).strip()[:200]}")
            finally:
                points.append(
                    await client.machine.capture(
                        branch.id, name=f"{label}-{index}",
                        labels=_labels(label, index), wait=True, timeout=timeout,
                    )
                )
                await _acleanup(client, branch.id)

        async def check_point(at: int) -> bool:
            branch = await _aresume(client, points[at], f"{label}-check-{at}", timeout)
            started = time.monotonic()
            try:
                outcome = await _arun_action(client, branch, check, timeout)
                ok = bool(getattr(outcome, "ok", outcome))
                text = _check_text(outcome)
            finally:
                seconds = time.monotonic() - started
                await _acleanup(client, branch.id)
            probe(at, branch, ok, text, seconds)
            return ok

        n = len(steps)
        if await check_point(n):
            return result(first_bad=None, reproduced=False)
        if not await check_point(0):
            return result(first_bad=0, reproduced=True, initial_bad=True)
        lo, hi = 0, n
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if await check_point(mid):
                lo = mid
            else:
                hi = mid
        return result(first_bad=hi, reproduced=True, culprit=steps[hi - 1])
    except Exception as error:
        return result(
            first_bad=None,
            reproduced=False,
            error=f"{type(error).__name__}: {error}",
        )
    finally:
        if owns_base and base is not None:
            await _acleanup(client, base)
        if not keep_points:
            for point in reversed(points):
                with suppress(VirtaxError):
                    await client.point.remove(point.id)
