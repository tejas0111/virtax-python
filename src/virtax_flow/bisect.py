"""Checkpointed binary search for the first bad step of a running machine.

Find the first step that broke a working machine without re-running the prefix:

    from virtax_flow.bisect import bisect

    result = bisect(
        client,
        from_=machine.id,
        steps=[
            ["sh", "-c", "echo v1 > /etc/app.conf"],
            ["sh", "-c", "echo v2 > /etc/app.conf"],
            ["sh", "-c", "echo bad > /etc/broken"],
        ],
        check=["healthy"],   # exit 0 means the check passes
    )
    print(result.first_bad, result.culprit)      # 3, ['sh', '-c', ...]

Every step is executed **once**. Each step's resulting state is held as a
virtax point (memory included); the check then runs on a warm fork resumed
from a point. Binary search over the checkpoint chain locates the first bad
step in at most ``ceil(log2(n)) + 3`` checks (including confirmation), instead of re-executing prefixes
from a cold machine ``1 + 2 + ... + n`` times.

Because points freeze running memory, this works for stateful workflows whose
steps cannot be repeated or inspected in place - migrations, config changes,
package installs, rewrites of an in-memory cache. It is a workflow only a
point-based hypervisor makes cheap. The predicate must be monotonic (once
broken, later checkpoints stay broken); ``confirm=True`` re-runs the culprit
step and check on a fresh fork so transient failures are not reported as a
cause. See ``docs/BISECT.md``.
"""

from __future__ import annotations

import inspect
import time
from collections.abc import Callable, Sequence
from contextlib import asynccontextmanager, contextmanager, suppress
from dataclasses import dataclass
from typing import Any

from . import _common, models
from ._pb.virtax.machine import model_pb2 as model
from .errors import Failure, VirtaxError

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
    cleaned_up: bool = True
    check_seconds: float | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "at": self.at,
            "ok": self.ok,
            "seconds": round(self.seconds, 6),
            "check_seconds": None if self.check_seconds is None else round(self.check_seconds, 6),
            "branch": self.branch,
            "cleaned_up": self.cleaned_up,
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
    linear_checks: int = 0
    seconds: float = 0.0
    initial_bad: bool = False
    confirmed: bool | None = None
    error: str | None = None
    strategy: str = "checkpointed"
    plan: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if not self.linear_checks and self.steps:
            self.linear_checks = self.steps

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
            "confirmed": self.confirmed,
            "culprit": culprit,
            "steps": self.steps,
            "checks_run": self.checks_run,
            "naive_replay_steps": self.naive_replay_steps,
            "linear_checks": self.linear_checks,
            "seconds": round(self.seconds, 6),
            "probe_order": list(self.probe_order),
            "probes": [probe.as_dict() for probe in self.probes],
            "checkpoints": [point.id for point in self.checkpoints],
            "error": self.error,
            "strategy": self.strategy,
            "plan": self.plan,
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
        if self.plan:
            lines.append(
                f"  planner  {self.strategy}: boundaries={self.plan['boundaries']}, "
                f"predicted={self.plan['expected_seconds']:.3f}s "
                f"({self.plan['reason']})"
            )
        if self.strategy == "checkpointed":
            lines.append(f"  budget   {self.steps} steps once (+1 confirmation), {self.checks_run} checks, "
                         f"{len(self.checkpoints)} points")
        else:
            lines.append(f"  budget   {self.strategy}: {self.checks_run} checks, "
                         f"{len(self.checkpoints)} points (counted step-by-step above)")
        lines.append(f"  vs replay of prefixes: {self.naive_replay_steps} step executions")
        lines.append(f"  vs linear in-place:    {self.steps} steps + {self.linear_checks} checks, 0 points")
        for probe in self.probes:
            mark = "PASS" if probe.ok else "FAIL"
            check = f" (check {probe.check_seconds:.3f}s)" if probe.check_seconds is not None else ""
            lines.append(
                f"  point {probe.at:>2}  {mark}  {probe.seconds:.3f}s{check}  "
                f"{probe.branch}  {probe.text.strip()[:60]}"
            )
        return "\n".join(lines)


def _labels(label: str, index: int) -> dict[str, str]:
    """Provenance written onto each captured point, visible on a real cluster."""
    return {"virtax_flow.bisect.run": label, "virtax_flow.bisect.step": str(index)}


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


def _cleanup(client, machine: str, disks: str = "all", *,
             errors: list[str] | None = None) -> bool:
    """Stop and remove a temporary branch; return whether cleanup succeeded."""
    cleaned = True
    with suppress(VirtaxError):
        client.machine.stop(machine)
    with suppress(VirtaxError, TimeoutError):
        client.machine.until(machine, "stopped", timeout=60)
    try:
        client.machine.remove(machine, disks=disks)
    except VirtaxError as error:
        cleaned = False
        if errors is not None:
            errors.append(f"machine {machine}: {error}")
    return cleaned


async def _acleanup(client, machine: str, disks: str = "all", *,
                    errors: list[str] | None = None) -> bool:
    """The async form of :func:`_cleanup`."""
    cleaned = True
    with suppress(VirtaxError):
        await client.machine.stop(machine)
    with suppress(VirtaxError, TimeoutError):
        await client.machine.until(machine, "stopped", timeout=60)
    try:
        await client.machine.remove(machine, disks=disks)
    except VirtaxError as error:
        cleaned = False
        if errors is not None:
            errors.append(f"machine {machine}: {error}")
    return cleaned


def _remove_disk_quietly(client, disk_id: str) -> None:
    """Remove a copied disk, ignoring only 'already gone' errors across SDKs."""
    try:
        client.disk.remove(disk_id)
    except Exception as error:
        code = getattr(error, "code", None)
        if code not in ("no-such-disk", "no-such-point") and type(error).__name__ not in (
            "Missing", "MissingError", "NoSuchDisk"
        ):
            raise


async def _aremove_disk_quietly(client, disk_id: str) -> None:
    try:
        await client.disk.remove(disk_id)
    except Exception as error:
        code = getattr(error, "code", None)
        if code not in ("no-such-disk", "no-such-point") and type(error).__name__ not in (
            "Missing", "MissingError", "NoSuchDisk"
        ):
            raise


@contextmanager
def _temporary_base(client, image: str, label: str, timeout: float | None):
    """Own each startup resource before waiting for its next state."""
    boot = client.disk.from_image(image)
    base = None
    try:
        client.disk.ready(boot.id, timeout=timeout, strict=True)
        base = client.machine.create(
            boot.id, name=f"{label}-base", args=["sleep", "3600"],
            wait=False, timeout=timeout,
        )
        client.machine.until(base.id, "running", timeout=timeout)
        yield base.id
    finally:
        # Do not delete a disk still needed by a machine whose removal failed.
        if base is None or _cleanup(client, base.id):
            _remove_disk_quietly(client, boot.id)


@asynccontextmanager
async def _atemporary_base(client, image: str, label: str, timeout: float | None):
    boot = await client.disk.from_image(image)
    base = None
    try:
        await client.disk.ready(boot.id, timeout=timeout, strict=True)
        base = await client.machine.create(
            boot.id, name=f"{label}-base", args=["sleep", "3600"],
            wait=False, timeout=timeout,
        )
        await client.machine.until(base.id, "running", timeout=timeout)
        yield base.id
    finally:
        if base is None or await _acleanup(client, base.id):
            await _aremove_disk_quietly(client, boot.id)


def _validate_options(image, name, strategy, segment_size, max_points) -> None:
    for key, value in (("image", image), ("name", name)):
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError(f"{key} must be a non-empty string")
    if not isinstance(strategy, str) or strategy not in (
        "auto", "linear", "segmented", "checkpointed",
    ):
        raise ValueError(f"unknown strategy {strategy!r}")
    for key, value, minimum in (("max_points", max_points, 1), ("segment_size", segment_size, 2)):
        if value is not None and (type(value) is not int or value < minimum):
            raise ValueError(f"{key} must be an integer of at least {minimum}")


def _resume_devices(point: models.Point, extra: dict[str, str]) -> list[model.Device]:
    """Restore adapters without reusing addresses, and mount only writable copies."""
    devices: list[model.Device] = []
    mounts: dict[str, str] = {}
    if point.raw is not None:
        for device in point.raw.shape.devices:
            if device.HasField("net"):
                devices.append(_common.net_device(device.net.name, device.net.network))
            elif device.HasField("block") and device.block.HasField("mount_at"):
                mounts[device.block.name] = device.block.mount_at
    devices.extend(_common.block_device(key, disk, mounts.get(key)) for key, disk in extra.items())
    return devices


def _resume(client, point: models.Point, name: str, timeout: float | None,
            copies: list[str] | None = None, *,
            machines: list[str] | None = None) -> models.Machine:
    """Start a machine from a point, copying every disk the point holds.

    ``machine.create(point=p)`` alone copies only the boot disk. Copying all
    point disks here keeps extra block disks intact, matching ``machine.fork``.
    """
    boot = point.disks.get("boot")
    if boot is None:
        raise VirtaxError(
            Failure("conflict", "no-boot-disk", "the point has no boot disk", {"point": point.id})
        )
    made: list[str] = []
    machine = None
    try:
        boot_copy = ""
        extra: dict[str, str] = {}
        for disk_name, disk_id in point.disks.items():
            copy = client.disk.copy(disk_id, name=f"{name}-{disk_name}")
            made.append(copy.id)
            if copies is not None:
                copies.append(copy.id)
            ready = client.disk.ready(copy.id, timeout=timeout, strict=True)
            if disk_name == "boot":
                boot_copy = ready.id
            else:
                extra[disk_name] = ready.id
        machine = client.machine.create(
            point=point.id,
            point_disk=boot_copy,
            devices=_resume_devices(point, extra),
            name=name,
            wait=False,
            timeout=timeout,
        )
        if machines is not None:
            machines.append(machine.id)
        return client.machine.until(machine.id, "running", timeout=timeout)
    except BaseException as startup_error:
        cleanup_errors: list[str] = []
        machine_gone = machine is None
        if machine is not None:
            try:
                machine_gone = _cleanup(client, machine.id, disks="none", errors=cleanup_errors)
            except Exception as error:
                cleanup_errors.append(f"machine {machine.id}: {error}")
            if machine_gone and machines is not None:
                machines.remove(machine.id)
            if not machine_gone:
                cleanup_errors.append(f"machine {machine.id}: removal unconfirmed")
        retained = list(made)
        for copy_id in made:
            if not machine_gone:
                break  # Never release disks still attached to a retained machine.
            try:
                _remove_disk_quietly(client, copy_id)
            except Exception as error:
                cleanup_errors.append(f"copied disk {copy_id}: {error}")
            else:
                retained.remove(copy_id)
                if copies is not None and copy_id in copies:
                    copies.remove(copy_id)
        if cleanup_errors:
            raise VirtaxError(Failure(
                "conflict", "cleanup-failed", "fork startup failed; cleanup incomplete",
                {"machine": machine.id if not machine_gone and machine else None,
                 "point": point.id, "copies": retained, "cleanup_errors": cleanup_errors},
            )) from startup_error
        raise


async def _aresume(
    client, point: models.Point, name: str, timeout: float | None,
    copies: list[str] | None = None,
) -> models.Machine:
    """The async form of :func:`_resume`."""
    boot = point.disks.get("boot")
    if boot is None:
        raise VirtaxError(
            Failure("conflict", "no-boot-disk", "the point has no boot disk", {"point": point.id})
        )
    made: list[str] = []
    machine = None
    try:
        boot_copy = ""
        extra: dict[str, str] = {}
        for disk_name, disk_id in point.disks.items():
            copy = await client.disk.copy(disk_id, name=f"{name}-{disk_name}")
            made.append(copy.id)
            if copies is not None:
                copies.append(copy.id)
            ready = await client.disk.ready(copy.id, timeout=timeout, strict=True)
            if disk_name == "boot":
                boot_copy = ready.id
            else:
                extra[disk_name] = ready.id
        machine = await client.machine.create(
            point=point.id,
            point_disk=boot_copy,
            devices=_resume_devices(point, extra),
            name=name,
            wait=False,
            timeout=timeout,
        )
        return await client.machine.until(machine.id, "running", timeout=timeout)
    except BaseException as startup_error:
        cleanup_errors: list[str] = []
        machine_gone = machine is None
        if machine is not None:
            try:
                machine_gone = await _acleanup(
                    client, machine.id, disks="none", errors=cleanup_errors,
                )
            except Exception as error:
                cleanup_errors.append(f"machine {machine.id}: {error}")
            if not machine_gone:
                cleanup_errors.append(f"machine {machine.id}: removal unconfirmed")
        retained = list(made)
        for copy_id in made:
            if not machine_gone:
                break
            try:
                await _aremove_disk_quietly(client, copy_id)
            except Exception as error:
                cleanup_errors.append(f"copied disk {copy_id}: {error}")
            else:
                retained.remove(copy_id)
                if copies is not None and copy_id in copies:
                    copies.remove(copy_id)
        if cleanup_errors:
            raise VirtaxError(Failure(
                "conflict", "cleanup-failed", "fork startup failed; cleanup incomplete",
                {"machine": machine.id if not machine_gone and machine else None,
                 "point": point.id, "copies": retained, "cleanup_errors": cleanup_errors},
            )) from startup_error
        raise


def _run_action(client, branch: models.Machine, action: Action, timeout: float | None):
    if callable(action):
        return action(branch)
    return client.machine.exec(branch.id, _command(action), timeout=timeout)


async def _arun_action(client, branch: models.Machine, action: Action, timeout: float | None):
    if callable(action):
        outcome = action(branch)
        return await outcome if inspect.isawaitable(outcome) else outcome
    return await client.machine.exec(branch.id, _command(action), timeout=timeout)


def _ensure_step_ok(outcome: Any, index: int) -> None:
    if hasattr(outcome, "ok") and not outcome.ok:
        raise RuntimeError(f"step {index} failed: {_check_text(outcome).strip()[:200]}")


async def _aensure_step_ok(outcome: Any, index: int) -> None:
    _ensure_step_ok(outcome, index)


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
    confirm: bool = True,
    on_probe: Callable[[Probe], None] | None = None,
    strategy: str = "checkpointed",
    allow_in_place: bool = False,
    costs: Any = None,
    segment_size: int | None = None,
    max_points: int | None = None,
) -> BisectResult:
    """Find the first step in ``steps`` that makes ``check`` fail.

    ``from_`` is a running machine to start from; alternatively ``image``
    creates a temporary boot machine. ``steps`` are commands (a word list or a
    shell string) or callables taking the branch machine. ``check`` is a
    command whose exit code is the predicate, or a callable returning a truthy
    value for "passes". For commands, exit code 0 means pass (and for a step,
    that it succeeded); non-zero means fail.

    The failure is assumed monotonic: once broken, later checkpoints stay
    broken. With ``confirm=True`` (the default), the culprit step and check are
    re-run on a fresh fork from the previous checkpoint; a transient failure is
    reported as ``reproduced=False, confirmed=False`` instead of a false cause.
    A step command that exits non-zero raises ``RuntimeError`` (the check,
    not a broken step command, is the failure predicate). Unexpected
    exceptions propagate after cleanup.

    All temporary branches are removed, and the checkpoint chain is removed
    unless ``keep_points=True``. ``on_probe(probe)`` is called as each health
    check finishes, so callers can draw the search live.

    ``strategy`` defaults to ``"checkpointed"`` (one point per step). With
    ``"auto"``, costs are calibrated on ``client`` (or supplied as a
    :class:`virtax_flow.planner.CostModel`) to choose between segmented and
    full checkpointing. Both isolate each check on a fresh fork. Only set
    ``allow_in_place=True`` to admit linear or force ``strategy="linear"``
    if repeated checks are idempotent and cannot affect later steps.
    """
    steps = list(steps)
    _validate_options(image, name, strategy, segment_size, max_points)
    if not steps:
        raise ValueError("give at least one step")
    if from_ is None and image is not None:
        # Provision here, before strategy dispatch, so checkpointed, planned,
        # and CLI callers share the same exception-safe startup ownership.
        with _temporary_base(client, image, name or "bisect", timeout) as base:
            return bisect(
                client, steps, check, from_=base, name=name, timeout=timeout,
                keep_points=keep_points, confirm=confirm, on_probe=on_probe,
                strategy=strategy, allow_in_place=allow_in_place, costs=costs,
                segment_size=segment_size, max_points=max_points,
            )
    if max_points is not None and max_points < 1:
        raise ValueError("max_points must be at least 1")
    # A budget smaller than the full chain forces budgeted strategy selection
    # instead of silently capturing N+1 points on the classic path.
    if (
        strategy == "checkpointed"
        and max_points is not None
        and max_points < len(steps) + 1
    ):
        strategy = "auto"
    if strategy == "checkpointed" and costs is not None:
        raise ValueError("costs= is only used by planned strategies; set strategy='auto'")
    if strategy != "checkpointed":
        from .planned import bisect_planned

        return bisect_planned(
            client, steps, check, from_=from_, image=image, name=name,
            timeout=timeout, keep_points=keep_points, confirm=confirm,
            on_probe=on_probe, strategy=strategy, costs=costs,
            allow_in_place=allow_in_place,
            segment_size=segment_size, max_points=max_points,
        )
    if not steps:
        raise ValueError("give at least one step")
    if from_ is None and image is None:
        raise ValueError("give from_ (a running machine) or image=")
    begun = time.monotonic()
    points: list[models.Point] = []
    probes: list[Probe] = []
    copies: list[str] = []
    base = from_.id if isinstance(from_, models.Machine) else from_
    label = name or "bisect"

    def probe(at: int, branch: models.Machine, ok: bool, text: str,
              seconds: float, check_seconds: float | None = None,
              cleaned_up: bool = True) -> None:
        entry = Probe(at=at, ok=ok, seconds=seconds, branch=branch.id,
                      text=text, check_seconds=check_seconds,
                      cleaned_up=cleaned_up)
        probes.append(entry)
        if on_probe is not None:
            on_probe(entry)

    try:
        points.append(
            client.machine.capture(
                base, name=f"{label}-0", labels=_labels(label, 0),
                wait=True, timeout=timeout,
            )
        )

        # Execute each step exactly once, saving the resulting state as a point.
        for index, action in enumerate(steps, 1):
            branch = _resume(client, points[-1], f"{label}-step-{index}", timeout, copies)
            try:
                outcome = _run_action(client, branch, action, timeout)
                _ensure_step_ok(outcome, index)
                points.append(
                    client.machine.capture(
                        branch.id, name=f"{label}-{index}",
                        labels=_labels(label, index), wait=True, timeout=timeout,
                    )
                )
            finally:
                # The point just captured freezes this branch's boot disk, so
                # remove the machine without its disks; copies are removed
                # after all points are gone.
                _cleanup(client, branch.id, disks="none")

        def check_point(at: int) -> bool:
            started = time.monotonic()
            probe_copies: list[str] = []
            branch = _resume(client, points[at], f"{label}-check-{at}", timeout, probe_copies)
            check_began = time.monotonic()
            try:
                outcome = _run_action(client, branch, check, timeout)
                ok = bool(getattr(outcome, "ok", outcome))
                text = _check_text(outcome)
            finally:
                check_seconds = time.monotonic() - check_began
                seconds = time.monotonic() - started
                cleaned_up = _cleanup(client, branch.id)
                for copy_id in reversed(probe_copies):
                    _remove_disk_quietly(client, copy_id)
            probe(at, branch, ok, text, seconds, check_seconds, cleaned_up)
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
        confirmed: bool | None = True if confirm else None
        if confirm:
            # Re-run the culprit step and the check on a fresh fork so a
            # transient failure is never reported as a deterministic cause.
            started = time.monotonic()
            probe_copies: list[str] = []
            branch = _resume(client, points[hi - 1], f"{label}-confirm", timeout, probe_copies)
            check_began = time.monotonic()
            step_ok = True
            try:
                step_result = _run_action(client, branch, steps[hi - 1], timeout)
                step_ok = getattr(step_result, "ok", True)
                if step_ok:
                    outcome = _run_action(client, branch, check, timeout)
                    ok = bool(getattr(outcome, "ok", outcome))
                    text = _check_text(outcome)
                else:
                    ok, text = False, f"culprit step failed on confirmation (check not run): {_check_text(step_result).strip()[:200]}"
            finally:
                check_seconds = time.monotonic() - check_began
                seconds = time.monotonic() - started
                cleaned_up = _cleanup(client, branch.id)
                for copy_id in reversed(probe_copies):
                    _remove_disk_quietly(client, copy_id)
            probe(hi, branch, ok, text, seconds, check_seconds, cleaned_up)
            # A culprit step that fails only on re-run means the
            # confirmation environment is not reproducible, not that
            # the step is the deterministic cause.
            confirmed = (not ok) if step_ok else False
        return BisectResult(
            first_bad=hi if confirmed is not False else None,
            reproduced=confirmed if confirmed is not None else True,
            confirmed=confirmed,
            culprit=steps[hi - 1] if confirmed is not False else None,
            probes=tuple(probes),
            checkpoints=tuple(points),
            steps=n,
            checks_run=len(probes),
            naive_replay_steps=n * (n + 1) // 2,
            seconds=time.monotonic() - begun,
            error=None if confirmed is not False else (
                probes[-1].text if probes[-1].text.startswith("culprit step failed")
                else "the failure did not reproduce when the culprit step was re-run"
            ),
        )
    finally:
        if not keep_points:
            for point in reversed(points):
                with suppress(VirtaxError):
                    client.point.remove(point.id)
        # With keep_points=True, the points hold their frozen copied disks, so
        # release those copies only after the caller removes the points.
        if not keep_points:
            for copy_id in reversed(copies):
                _remove_disk_quietly(client, copy_id)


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
    confirm: bool = True,
    on_probe: Callable[[Probe], None] | None = None,
    strategy: str = "checkpointed",
    allow_in_place: bool = False,
    costs: Any = None,
    segment_size: int | None = None,
    max_points: int | None = None,
) -> BisectResult:
    """The async form of :func:`bisect`."""
    steps = list(steps)
    _validate_options(image, name, strategy, segment_size, max_points)
    if not steps:
        raise ValueError("give at least one step")
    if from_ is None and image is not None:
        async with _atemporary_base(client, image, name or "bisect", timeout) as base:
            return await abisect(
                client, steps, check, from_=base, name=name, timeout=timeout,
                keep_points=keep_points, confirm=confirm, on_probe=on_probe,
                strategy=strategy, allow_in_place=allow_in_place, costs=costs,
                segment_size=segment_size, max_points=max_points,
            )
    if max_points is not None and max_points < 1:
        raise ValueError("max_points must be at least 1")
    if (
        strategy == "checkpointed"
        and max_points is not None
        and max_points < len(steps) + 1
    ):
        strategy = "auto"
    if strategy == "checkpointed" and costs is not None:
        raise ValueError("costs= is only used by planned strategies; set strategy='auto'")
    if strategy != "checkpointed":
        from .planned import abisect_planned

        return await abisect_planned(
            client, steps, check, from_=from_, image=image, name=name,
            timeout=timeout, keep_points=keep_points, confirm=confirm,
            on_probe=on_probe, strategy=strategy, costs=costs,
            allow_in_place=allow_in_place,
            segment_size=segment_size, max_points=max_points,
        )
    if not steps:
        raise ValueError("give at least one step")
    if from_ is None and image is None:
        raise ValueError("give from_ (a running machine) or image=")
    begun = time.monotonic()
    points: list[models.Point] = []
    probes: list[Probe] = []
    copies: list[str] = []
    base = from_.id if isinstance(from_, models.Machine) else from_
    label = name or "bisect"

    def probe(at: int, branch: models.Machine, ok: bool, text: str,
              seconds: float, check_seconds: float | None = None,
              cleaned_up: bool = True) -> None:
        entry = Probe(at=at, ok=ok, seconds=seconds, branch=branch.id,
                      text=text, check_seconds=check_seconds,
                      cleaned_up=cleaned_up)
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
        points.append(
            await client.machine.capture(
                base, name=f"{label}-0", labels=_labels(label, 0),
                wait=True, timeout=timeout,
            )
        )
        for index, action in enumerate(steps, 1):
            branch = await _aresume(client, points[-1], f"{label}-step-{index}", timeout, copies)
            try:
                outcome = await _arun_action(client, branch, action, timeout)
                await _aensure_step_ok(outcome, index)
                points.append(
                    await client.machine.capture(
                        branch.id, name=f"{label}-{index}",
                        labels=_labels(label, index), wait=True, timeout=timeout,
                    )
                )
            finally:
                await _acleanup(client, branch.id, disks="none")

        async def check_point(at: int) -> bool:
            started = time.monotonic()
            probe_copies: list[str] = []
            branch = await _aresume(client, points[at], f"{label}-check-{at}", timeout, probe_copies)
            check_began = time.monotonic()
            try:
                outcome = await _arun_action(client, branch, check, timeout)
                ok = bool(getattr(outcome, "ok", outcome))
                text = _check_text(outcome)
            finally:
                check_seconds = time.monotonic() - check_began
                seconds = time.monotonic() - started
                cleaned_up = await _acleanup(client, branch.id)
                for copy_id in reversed(probe_copies):
                    await _aremove_disk_quietly(client, copy_id)
            probe(at, branch, ok, text, seconds, check_seconds, cleaned_up)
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
        confirmed: bool | None = True if confirm else None
        if confirm:
            started = time.monotonic()
            probe_copies: list[str] = []
            branch = await _aresume(client, points[hi - 1], f"{label}-confirm", timeout, probe_copies)
            check_began = time.monotonic()
            step_ok = True
            try:
                step_result = await _arun_action(client, branch, steps[hi - 1], timeout)
                step_ok = getattr(step_result, "ok", True)
                if step_ok:
                    outcome = await _arun_action(client, branch, check, timeout)
                    ok = bool(getattr(outcome, "ok", outcome))
                    text = _check_text(outcome)
                else:
                    ok, text = False, f"culprit step failed on confirmation (check not run): {_check_text(step_result).strip()[:200]}"
            finally:
                check_seconds = time.monotonic() - check_began
                seconds = time.monotonic() - started
                cleaned_up = await _acleanup(client, branch.id)
                for copy_id in reversed(probe_copies):
                    await _aremove_disk_quietly(client, copy_id)
            probe(hi, branch, ok, text, seconds, check_seconds, cleaned_up)
            # A culprit step that fails only on re-run means the
            # confirmation environment is not reproducible, not that
            # the step is the deterministic cause.
            confirmed = (not ok) if step_ok else False
        return result(
            first_bad=hi if confirmed is not False else None,
            reproduced=confirmed if confirmed is not None else True,
            confirmed=confirmed,
            culprit=steps[hi - 1] if confirmed is not False else None,
            error=None if confirmed is not False else (
                probes[-1].text if probes[-1].text.startswith("culprit step failed")
                else "the failure did not reproduce when the culprit step was re-run"
            ),
        )
    finally:
        if not keep_points:
            for point in reversed(points):
                with suppress(VirtaxError):
                    await client.point.remove(point.id)
        if not keep_points:
            for copy_id in reversed(copies):
                await _aremove_disk_quietly(client, copy_id)
