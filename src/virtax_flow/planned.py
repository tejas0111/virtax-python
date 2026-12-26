"""Strategy-aware bisect engine driven by :mod:`virtax_flow.planner`.

Executes the strategy chosen by `planner.plan`: linear in-place, strided
segment checkpoints, or the full checkpoint chain. All temporary machines,
copied disks and points are removed in `finally`, including on exceptions.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from typing import Any

from . import models
from .bisect import (
    Action,
    BisectResult,
    Probe,
    _acleanup,
    _aensure_step_ok,
    _aremove_disk_quietly,
    _aresume,
    _arun_action,
    _check_text,
    _cleanup,
    _ensure_step_ok,
    _labels,
    _remove_disk_quietly,
    _resume,
    _run_action,
)
from .errors import VirtaxError
from .planner import CostModel, Plan, plan


def _calibrate(client, base: str, steps: Sequence[Action], check: Action,
               *, timeout: float | None, label: str) -> CostModel:
    """Measure capture, fork, step and check costs on the target client.

    Two captures, one fork, one step and one check are timed; all other steps are
    assumed to cost the same as the first (pass ``costs=`` for heterogeneous
    steps). Every temporary point, branch and disk copy is removed afterwards.
    """
    begun = time.monotonic()
    point0 = client.machine.capture(
        base, name=f"{label}-cal-0", wait=True, timeout=timeout
    )
    point_sec = time.monotonic() - begun
    copies: list[str] = []
    branch: models.Machine | None = None
    point1 = None
    step_sec = 0.0
    capture2_sec = 0.0
    check_sec = 0.0
    cleanup_sec = 0.0
    fork_sec = 0.0
    try:
        branch = _resume(client, point0, f"{label}-cal-step", timeout, copies)
        fork_sec = time.monotonic() - begun - point_sec
        # Release point 0 before capturing point 1 so calibration itself never
        # holds more than one frozen point (max_points=1 invariant).
        with suppress(VirtaxError):
            client.point.remove(point0.id)
        point0 = None
        step_began = time.monotonic()
        # Only the timing matters; a bad first step is fine here.
        with suppress(Exception):
            _run_action(client, branch, steps[0], timeout)
        step_sec = time.monotonic() - step_began
        cap_began = time.monotonic()
        point1 = client.machine.capture(
            branch.id, name=f"{label}-cal-1", wait=True, timeout=timeout
        )
        capture2_sec = time.monotonic() - cap_began
        check_began = time.monotonic()
        with suppress(Exception):
            _run_action(client, branch, check, timeout)
        check_sec = time.monotonic() - check_began
    finally:
        if branch is not None:
            cleanup_began = time.monotonic()
            _cleanup(client, branch.id, disks="none")
            cleanup_sec = time.monotonic() - cleanup_began
        # Remove points before their frozen disk copies.
        for point in (point1, point0):
            if point is not None:
                with suppress(VirtaxError):
                    client.point.remove(point.id)
        for copy_id in reversed(copies):
            _remove_disk_quietly(client, copy_id)
    return CostModel(
        step_seconds=(step_sec,) * len(steps),
        point=(point_sec + capture2_sec) / 2,
        fork=fork_sec + cleanup_sec,
        check=check_sec,
    )


async def _acalibrate(client, base: str, steps: Sequence[Action], check: Action,
                      *, timeout: float | None, label: str) -> CostModel:
    begun = time.monotonic()
    point0 = await client.machine.capture(
        base, name=f"{label}-cal-0", wait=True, timeout=timeout
    )
    point_sec = time.monotonic() - begun
    copies: list[str] = []
    branch: models.Machine | None = None
    point1 = None
    step_sec = 0.0
    capture2_sec = 0.0
    check_sec = 0.0
    cleanup_sec = 0.0
    fork_sec = 0.0
    try:
        branch = await _aresume(client, point0, f"{label}-cal-step", timeout, copies)
        fork_sec = time.monotonic() - begun - point_sec
        with suppress(VirtaxError):
            await client.point.remove(point0.id)
        point0 = None
        step_began = time.monotonic()
        with suppress(Exception):
            await _arun_action(client, branch, steps[0], timeout)
        step_sec = time.monotonic() - step_began
        cap_began = time.monotonic()
        point1 = await client.machine.capture(
            branch.id, name=f"{label}-cal-1", wait=True, timeout=timeout
        )
        capture2_sec = time.monotonic() - cap_began
        check_began = time.monotonic()
        with suppress(Exception):
            await _arun_action(client, branch, check, timeout)
        check_sec = time.monotonic() - check_began
    finally:
        if branch is not None:
            cleanup_began = time.monotonic()
            await _acleanup(client, branch.id, disks="none")
            cleanup_sec = time.monotonic() - cleanup_began
        for point in (point1, point0):
            if point is not None:
                with suppress(VirtaxError):
                    await client.point.remove(point.id)
        for copy_id in reversed(copies):
            await _aremove_disk_quietly(client, copy_id)
    return CostModel(
        step_seconds=(step_sec,) * len(steps),
        point=(point_sec + capture2_sec) / 2,
        fork=fork_sec + cleanup_sec,
        check=check_sec,
    )


@dataclass
class _State:
    begun: float
    points: dict[int, models.Point]
    probes: list[Probe]
    copies: list[str]


def _result(state: _State, *, n: int, strategy: str, chosen: Plan | None,
            **kwargs: Any) -> BisectResult:
    return BisectResult(
        probes=tuple(state.probes),
        checkpoints=tuple(state.points[index] for index in sorted(state.points)),
        steps=n,
        checks_run=len(state.probes),
        naive_replay_steps=n * (n + 1) // 2,
        seconds=time.monotonic() - state.begun,
        strategy=strategy,
        plan=chosen.as_dict() if chosen is not None else None,
        **kwargs,
    )


def bisect_planned(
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
    strategy: str = "auto",
    allow_in_place: bool = False,
    costs: CostModel | None = None,
    segment_size: int | None = None,
    max_points: int | None = None,
) -> BisectResult:
    """Cost-planned bisect (sync), selecting linear/segmented/checkpointed."""
    steps = list(steps)
    n = len(steps)
    if not steps:
        raise ValueError("give at least one step")
    if from_ is None and image is None:
        raise ValueError("give from_ (a running machine) or image=")
    label = name or "bisect"
    begun = time.monotonic()
    state = _State(begun=begun, points={}, probes=[], copies=[])
    owns_base = from_ is None
    base: str | None = None
    chosen: Plan | None = None

    def probe(at: int, branch: models.Machine, ok: bool, text: str,
              seconds: float, check_seconds: float | None = None,
              cleaned_up: bool = True) -> None:
        entry = Probe(at=at, ok=ok, seconds=seconds, branch=branch.id,
                      text=text, check_seconds=check_seconds,
                      cleaned_up=cleaned_up)
        state.probes.append(entry)
        if on_probe is not None:
            on_probe(entry)

    try:
        if owns_base:
            assert image is not None
            boot = client.image.oci(image, timeout=timeout)
            base = client.machine.create(
                boot.id, name=f"{label}-base", args=["sleep", "3600"], wait=True, timeout=timeout
            ).id
        else:
            base = from_.id if isinstance(from_, models.Machine) else from_

        assert base is not None
        if costs is None:
            costs = _calibrate(client, base, steps, check, timeout=timeout, label=label)
        chosen = plan(
            costs, strategy=strategy, segment_size=segment_size, max_points=max_points,
            allow_in_place=allow_in_place,
        )
        mode, boundaries = chosen.strategy, chosen.boundaries

        state.points[0] = client.machine.capture(
            base, name=f"{label}-0", labels=_labels(label, 0),
            wait=True, timeout=timeout,
        )

        # Forward pass: execute each step exactly once, capturing a point at
        # every chosen boundary; run the steps inside a segment in place.
        # Linear executes its steps during the in-place search below instead.
        if mode != "linear":
            for s in range(1, len(boundaries)):
                a, b = boundaries[s - 1], boundaries[s]
                branch = _resume(client, state.points[a], f"{label}-seg-{s}", timeout, state.copies)
                try:
                    for index in range(a + 1, b + 1):
                        outcome = _run_action(client, branch, steps[index - 1], timeout)
                        _ensure_step_ok(outcome, index)
                    state.points[b] = client.machine.capture(
                        branch.id, name=f"{label}-{b}", labels=_labels(label, b),
                        wait=True, timeout=timeout,
                    )
                finally:
                    _cleanup(client, branch.id, disks="none")

        def check_point(at: int) -> bool:
            started = time.monotonic()
            probe_copies: list[str] = []
            branch = _resume(client, state.points[at], f"{label}-check-{at}", timeout, probe_copies)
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

        def check_step(at: int, start: int) -> bool:
            """Replay steps start+1..at from checkpoint `start`, then check."""
            started = time.monotonic()
            probe_copies: list[str] = []
            branch = _resume(client, state.points[start], f"{label}-probe-{at}", timeout, probe_copies)
            check_began = time.monotonic()
            try:
                for index in range(start + 1, at + 1):
                    outcome = _run_action(client, branch, steps[index - 1], timeout)
                    _ensure_step_ok(outcome, index)
                check_began = time.monotonic()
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

        if mode == "linear":
            # True linear in-place: check point 0 first, then run one
            # disposable branch step by step, stopping at the first failure.
            if not check_point(0):
                return _result(state, n=n, strategy=mode, chosen=chosen,
                               first_bad=0, reproduced=True, initial_bad=True)
            started = time.monotonic()
            probe_copies: list[str] = []
            branch = _resume(client, state.points[0], f"{label}-linear", timeout, probe_copies)
            hi = 0
            cleanup_ok = True
            try:
                for index in range(1, n + 1):
                    outcome = _run_action(client, branch, steps[index - 1], timeout)
                    _ensure_step_ok(outcome, index)
                    check_began = time.monotonic()
                    result = _run_action(client, branch, check, timeout)
                    ok = bool(getattr(result, "ok", result))
                    text = _check_text(result)
                    check_seconds = time.monotonic() - check_began
                    probe(index, branch, ok, text,
                          time.monotonic() - started, check_seconds, True)
                    started = time.monotonic()
                    if not ok:
                        hi = index
                        break
            finally:
                cleanup_ok = _cleanup(client, branch.id)
                if state.probes:
                    state.probes[-1] = replace(state.probes[-1], cleaned_up=cleanup_ok)
                for copy_id in reversed(probe_copies):
                    _remove_disk_quietly(client, copy_id)
            if hi == 0:
                return _result(
                    state, n=n, strategy=mode, chosen=chosen,
                    first_bad=None, reproduced=False,
                    error="the failure did not reproduce during the linear pass",
                )
        else:
            if check_point(n):
                return _result(state, n=n, strategy=mode, chosen=chosen,
                               first_bad=None, reproduced=False)
            if not check_point(0):
                return _result(state, n=n, strategy=mode, chosen=chosen,
                               first_bad=0, reproduced=True, initial_bad=True)
            # Binary search over interior checkpoint boundaries, then within
            # the failing segment using prefix replay from its start boundary.
            lo_b, hi_b = 0, len(boundaries) - 1
            while hi_b - lo_b > 1:
                mid = (lo_b + hi_b) // 2
                if check_point(boundaries[mid]):
                    lo_b = mid
                else:
                    hi_b = mid
            start = boundaries[lo_b]
            lo, hi = start, boundaries[hi_b]
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if check_step(mid, start):
                    lo = mid
                else:
                    hi = mid
        confirmed: bool | None = True if confirm else None
        if confirm:
            start = 0 if mode == "linear" else start
            started = time.monotonic()
            probe_copies = []
            branch = _resume(client, state.points[start], f"{label}-confirm", timeout, probe_copies)
            check_began = time.monotonic()
            try:
                for index in range(start + 1, hi):
                    outcome = _run_action(client, branch, steps[index - 1], timeout)
                    _ensure_step_ok(outcome, index)
                step_result = _run_action(client, branch, steps[hi - 1], timeout)
                step_ok = getattr(step_result, "ok", True)
                if step_ok:
                    outcome = _run_action(client, branch, check, timeout)
                    ok = bool(getattr(outcome, "ok", outcome))
                    text = _check_text(outcome)
                else:
                    ok, text = False, (
                        "culprit step failed on confirmation (check not run): "
                        + _check_text(step_result).strip()[:200]
                    )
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
        return _result(
            state, n=n, strategy=mode, chosen=chosen,
            first_bad=hi if confirmed is not False else None,
            reproduced=confirmed if confirmed is not None else True,
            confirmed=confirmed,
            culprit=steps[hi - 1] if confirmed is not False else None,
            error=None if confirmed is not False else (
                state.probes[-1].text
                if state.probes[-1].text.startswith("culprit step failed")
                else "the failure did not reproduce when the culprit step was re-run"
            ),
        )
    finally:
        if owns_base and base is not None:
            _cleanup(client, base)
        if not keep_points:
            for index in reversed(sorted(state.points)):
                with suppress(VirtaxError):
                    client.point.remove(state.points[index].id)
            for copy_id in reversed(state.copies):
                _remove_disk_quietly(client, copy_id)


async def abisect_planned(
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
    strategy: str = "auto",
    allow_in_place: bool = False,
    costs: CostModel | None = None,
    segment_size: int | None = None,
    max_points: int | None = None,
) -> BisectResult:
    """Cost-planned bisect (async), selecting linear/segmented/checkpointed."""
    steps = list(steps)
    n = len(steps)
    if not steps:
        raise ValueError("give at least one step")
    if from_ is None and image is None:
        raise ValueError("give from_ (a running machine) or image=")
    label = name or "bisect"
    state = _State(begun=time.monotonic(), points={}, probes=[], copies=[])
    owns_base = from_ is None
    base: str | None = None
    chosen: Plan | None = None

    def probe(at: int, branch: models.Machine, ok: bool, text: str,
              seconds: float, check_seconds: float | None = None,
              cleaned_up: bool = True) -> None:
        entry = Probe(at=at, ok=ok, seconds=seconds, branch=branch.id,
                      text=text, check_seconds=check_seconds,
                      cleaned_up=cleaned_up)
        state.probes.append(entry)
        if on_probe is not None:
            on_probe(entry)

    try:
        if owns_base:
            assert image is not None
            boot = await client.image.oci(image, timeout=timeout)
            base = (await client.machine.create(
                boot.id, name=f"{label}-base", args=["sleep", "3600"], wait=True, timeout=timeout
            )).id
        else:
            base = from_.id if isinstance(from_, models.Machine) else from_

        assert base is not None
        if costs is None:
            costs = await _acalibrate(client, base, steps, check, timeout=timeout, label=label)
        chosen = plan(
            costs, strategy=strategy, segment_size=segment_size, max_points=max_points,
            allow_in_place=allow_in_place,
        )
        mode, boundaries = chosen.strategy, chosen.boundaries

        state.points[0] = await client.machine.capture(
            base, name=f"{label}-0", labels=_labels(label, 0),
            wait=True, timeout=timeout,
        )
        if mode != "linear":
            for s in range(1, len(boundaries)):
                a, b = boundaries[s - 1], boundaries[s]
                branch = await _aresume(client, state.points[a], f"{label}-seg-{s}", timeout, state.copies)
                try:
                    for index in range(a + 1, b + 1):
                        outcome = await _arun_action(client, branch, steps[index - 1], timeout)
                        await _aensure_step_ok(outcome, index)
                    state.points[b] = await client.machine.capture(
                        branch.id, name=f"{label}-{b}", labels=_labels(label, b),
                        wait=True, timeout=timeout,
                    )
                finally:
                    await _acleanup(client, branch.id, disks="none")

        async def check_point(at: int) -> bool:
            started = time.monotonic()
            probe_copies: list[str] = []
            branch = await _aresume(client, state.points[at], f"{label}-check-{at}", timeout, probe_copies)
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

        async def check_step(at: int, start: int) -> bool:
            started = time.monotonic()
            probe_copies: list[str] = []
            branch = await _aresume(client, state.points[start], f"{label}-probe-{at}", timeout, probe_copies)
            check_began = time.monotonic()
            try:
                for index in range(start + 1, at + 1):
                    outcome = await _arun_action(client, branch, steps[index - 1], timeout)
                    await _aensure_step_ok(outcome, index)
                check_began = time.monotonic()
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

        if mode == "linear":
            if not await check_point(0):
                return _result(state, n=n, strategy=mode, chosen=chosen,
                               first_bad=0, reproduced=True, initial_bad=True)
            started = time.monotonic()
            probe_copies: list[str] = []
            branch = await _aresume(client, state.points[0], f"{label}-linear", timeout, probe_copies)
            hi = 0
            try:
                for index in range(1, n + 1):
                    outcome = await _arun_action(client, branch, steps[index - 1], timeout)
                    await _aensure_step_ok(outcome, index)
                    check_began = time.monotonic()
                    result = await _arun_action(client, branch, check, timeout)
                    ok = bool(getattr(result, "ok", result))
                    text = _check_text(result)
                    check_seconds = time.monotonic() - check_began
                    probe(index, branch, ok, text,
                          time.monotonic() - started, check_seconds, True)
                    started = time.monotonic()
                    if not ok:
                        hi = index
                        break
            finally:
                cleanup_ok = await _acleanup(client, branch.id)
                if state.probes:
                    state.probes[-1] = replace(state.probes[-1], cleaned_up=cleanup_ok)
                for copy_id in reversed(probe_copies):
                    await _aremove_disk_quietly(client, copy_id)
            if hi == 0:
                return _result(
                    state, n=n, strategy=mode, chosen=chosen,
                    first_bad=None, reproduced=False,
                    error="the failure did not reproduce during the linear pass",
                )
        else:
            if await check_point(n):
                return _result(state, n=n, strategy=mode, chosen=chosen,
                               first_bad=None, reproduced=False)
            if not await check_point(0):
                return _result(state, n=n, strategy=mode, chosen=chosen,
                               first_bad=0, reproduced=True, initial_bad=True)
            lo_b, hi_b = 0, len(boundaries) - 1
            while hi_b - lo_b > 1:
                mid = (lo_b + hi_b) // 2
                if await check_point(boundaries[mid]):
                    lo_b = mid
                else:
                    hi_b = mid
            start = boundaries[lo_b]
            lo, hi = start, boundaries[hi_b]
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if await check_step(mid, start):
                    lo = mid
                else:
                    hi = mid
        confirmed: bool | None = True if confirm else None
        if confirm:
            start = 0 if mode == "linear" else start
            started = time.monotonic()
            probe_copies = []
            branch = await _aresume(client, state.points[start], f"{label}-confirm", timeout, probe_copies)
            check_began = time.monotonic()
            try:
                for index in range(start + 1, hi):
                    outcome = await _arun_action(client, branch, steps[index - 1], timeout)
                    await _aensure_step_ok(outcome, index)
                step_result = await _arun_action(client, branch, steps[hi - 1], timeout)
                step_ok = getattr(step_result, "ok", True)
                if step_ok:
                    outcome = await _arun_action(client, branch, check, timeout)
                    ok = bool(getattr(outcome, "ok", outcome))
                    text = _check_text(outcome)
                else:
                    ok, text = False, (
                        "culprit step failed on confirmation (check not run): "
                        + _check_text(step_result).strip()[:200]
                    )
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
        return _result(
            state, n=n, strategy=mode, chosen=chosen,
            first_bad=hi if confirmed is not False else None,
            reproduced=confirmed if confirmed is not None else True,
            confirmed=confirmed,
            culprit=steps[hi - 1] if confirmed is not False else None,
            error=None if confirmed is not False else (
                state.probes[-1].text
                if state.probes[-1].text.startswith("culprit step failed")
                else "the failure did not reproduce when the culprit step was re-run"
            ),
        )
    finally:
        if owns_base and base is not None:
            await _acleanup(client, base)
        if not keep_points:
            for index in reversed(sorted(state.points)):
                with suppress(VirtaxError):
                    await client.point.remove(state.points[index].id)
            for copy_id in reversed(state.copies):
                await _aremove_disk_quietly(client, copy_id)
