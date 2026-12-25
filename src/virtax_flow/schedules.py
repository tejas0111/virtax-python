"""Schedule Explorer: bounded model checking of concurrent actor schedules on forks.

Given a warm machine (or point), two or more actors with ordered steps, an
optional dependency DAG, and an invariant, ``explore_schedules`` enumerates
every legal interleaving, runs each one on a fresh fork, and reports:

* how many legal schedules exist, how many were checked, and what was left
  unexplored under ``max_forks``;
* every pass/fail outcome with its observation;
* a failing witness schedule;
* when both a passing and a failing schedule exist, a pair that differs by a
  single adjacent swap of two independent steps (the minimal counterexample);
* how many step executions were saved by caching prefixes as memory points
  under ``max_points``.

Step actions are SDK-native and work unchanged on a real cluster:

* ``{"cmd": [...]}`` — run a command in the guest (non-zero exits are invalid
  steps, never invariant failures);
* ``{"copy": ["/src", "/dst"]}`` — copy a guest file;
* ``{"increment": ["/src", "/dst"]}`` — read an integer from ``/src`` and write
  ``value + 1`` to ``/dst``;
* ``{"write": ["/path", "text"]}`` — write a literal guest file.

The invariant is ``{"cmd": [...]}`` (exit 0 passes) or
``{"equals": ["/path", "expected"]}`` (guest file text equals expected).
"""

from __future__ import annotations

import functools
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

from . import models
from .actions import (
    EvidenceMissing,
    evaluate_invariant,
    run_action,
    validate_action,
    validate_invariant,
)
from .bisect import _cleanup, _remove_disk_quietly, _resume
from .errors import VirtaxError


@dataclass(frozen=True)
class ScheduleStep:
    """One ordered actor operation."""

    id: str
    action: dict[str, Any]
    after: tuple[str, ...] = ()
    actor: str = ""


@dataclass(frozen=True)
class ScheduleOutcome:
    """The result of executing one complete legal schedule on a fork."""

    order: tuple[str, ...]
    status: str  # "pass" | "fail" | "invalid"
    text: str
    seconds: float
    steps_run: int
    prefix_used: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "order": list(self.order),
            "status": self.status,
            "text": self.text[:400],
            "seconds": round(self.seconds, 6),
            "steps_run": self.steps_run,
            "prefix_used": list(self.prefix_used),
        }


@dataclass
class ScheduleReport:
    """Bounded exploration report for a schedule scenario."""

    status: str
    complete: bool
    total_legal: int | None
    checked: int
    pass_count: int
    fail_count: int
    invalid_count: int
    unknown: int | None
    steps_executed: int
    cache_hits: int
    checkpoints: tuple[tuple[str, ...], ...] = field(default_factory=tuple)
    witness: dict[str, Any] | None = None
    swap: dict[str, Any] | None = None
    outcomes: tuple[ScheduleOutcome, ...] = field(default_factory=tuple)
    max_forks: int = 0
    max_points: int = 0
    seconds: float = 0.0
    cleanup_ok: bool = True
    cleanup_errors: tuple[str, ...] = ()
    checkpoint_errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "complete": self.complete,
            "total_legal": self.total_legal,
            "checked": self.checked,
            "pass_count": self.pass_count,
            "fail_count": self.fail_count,
            "invalid_count": self.invalid_count,
            "unknown": self.unknown,
            "steps_executed": self.steps_executed,
            "cache_hits": self.cache_hits,
            "checkpoints": [list(prefix) for prefix in self.checkpoints],
            "witness": self.witness,
            "swap": self.swap,
            "outcomes": [outcome.as_dict() for outcome in self.outcomes],
            "limits": {"max_forks": self.max_forks, "max_points": self.max_points},
            "seconds": round(self.seconds, 6),
            "cleanup_ok": self.cleanup_ok,
            "cleanup_errors": list(self.cleanup_errors),
            "checkpoint_errors": list(self.checkpoint_errors),
            "warnings": list(self.warnings),
        }

    def format(self) -> str:
        lines = ["virtax schedules (model check)"]
        known = "?" if self.total_legal is None else str(self.total_legal)
        lines.append(
            f"  result   {self.status}: {self.pass_count} pass, "
            f"{self.fail_count} fail, {self.invalid_count} invalid "
            f"({self.checked}/{known} schedules checked)"
        )
        if not self.complete:
            lines.append("  coverage incomplete: raise --max-forks to check every schedule")
        lines.append(
            f"  work     {self.steps_executed} step executions, "
            f"{self.cache_hits} cache hits, {len(self.checkpoints)} checkpoints"
        )
        if self.witness is not None:
            lines.append("  witness  fail  " + " ".join(self.witness["order"]))
            if self.witness.get("text"):
                lines.append("           " + str(self.witness["text"]).splitlines()[0][:160])
        if self.swap is not None:
            lines.append(
                "  swap     pass  " + " ".join(self.swap["pass_order"])
            )
            lines.append(
                "           fail  " + " ".join(self.swap["fail_order"])
            )
            lines.append(f"           adjacent swap at index {self.swap['index']}")
        if self.checkpoint_errors:
            lines.append("  note     checkpoint: " + "; ".join(self.checkpoint_errors)[:200])
        lines.extend(f"  warning  {warning}" for warning in self.warnings)
        if not self.cleanup_ok:
            lines.append("  cleanup  FAIL  " + "; ".join(self.cleanup_errors))
        return "\n".join(lines)


def _parse_action(raw: Mapping[str, Any], step_id: str) -> dict[str, Any]:
    keys = [
        key
        for key in ("cmd", "copy", "append", "write", "increment", "seq")
        if key in raw
    ]
    if len(keys) != 1:
        raise ValueError(
            f"step {step_id!r} needs exactly one action key from "
            "('cmd', 'copy', 'append', 'write', 'increment', 'seq')"
        )
    return validate_action({keys[0]: raw[keys[0]]}, step_id)


def _parse_actors(actors: Mapping[str, Sequence[Mapping[str, Any]]]) -> list[ScheduleStep]:
    if not isinstance(actors, Mapping):
        raise ValueError("actors must be an object mapping actor names to step lists")
    steps: list[ScheduleStep] = []
    seen: set[str] = set()
    for actor in sorted(actors):
        sequence = actors[actor]
        if isinstance(sequence, (str, bytes)) or not isinstance(sequence, Sequence):
            raise ValueError(f"actor {actor!r} must be a non-empty list of steps")
        if not sequence:
            raise ValueError(f"actor {actor!r} must have at least one step")
        for index, raw in enumerate(sequence, 1):
            if not isinstance(raw, Mapping):
                raise ValueError(f"actor {actor!r} step {index} must be an object")
            step_id = str(raw.get("id") or f"{actor}.{index}")
            if step_id in seen:
                raise ValueError(f"step id {step_id!r} must be unique")
            seen.add(step_id)
            after = raw.get("after", ())
            if isinstance(after, str):
                after = [after]
            if not isinstance(after, (list, tuple)) or not all(
                isinstance(item, str) for item in after
            ):
                raise ValueError(f"step {step_id!r} after must be a list of step ids")
            action_source = raw.get("action", raw)
            if not isinstance(action_source, Mapping):
                raise ValueError(f"step {step_id!r} action must be an object")
            action = _parse_action(action_source, step_id)
            steps.append(
                ScheduleStep(
                    id=step_id, action=action, after=tuple(after), actor=actor
                )
            )
    if not steps:
        raise ValueError("give at least one step")
    return steps


def _edges(
    steps: Sequence[ScheduleStep],
    actor_order: Mapping[str, Sequence[str]],
    requires: Sequence[Sequence[str]],
) -> dict[str, set[str]]:
    """Return prerequisites per step id, validating ids and acyclicity."""
    known = {step.id for step in steps}
    before: dict[str, set[str]] = {step.id: set() for step in steps}
    for step in steps:
        for parent in step.after:
            if parent not in known:
                raise ValueError(f"step {step.id!r} after unknown step {parent!r}")
            before[step.id].add(parent)
    for ids in actor_order.values():
        for previous, current in pairwise(ids):
            before[current].add(previous)
    if isinstance(requires, (str, bytes)) or not isinstance(requires, Sequence):
        raise ValueError("requires must be a list of [before, after] pairs")
    for edge in requires:
        if not isinstance(edge, (list, tuple)) or len(edge) != 2:
            raise ValueError("requires entries must be [before, after] pairs")
        parent, child = str(edge[0]), str(edge[1])
        if parent not in known or child not in known:
            raise ValueError(f"requires names an unknown step: {parent!r} -> {child!r}")
        if parent == child:
            raise ValueError(f"requires creates a cycle at {parent!r}")
        before[child].add(parent)
    # Kahn's algorithm for cycle detection and deterministic check.
    remaining = {step_id: set(parents) for step_id, parents in before.items()}
    ready = sorted(step_id for step_id, parents in remaining.items() if not parents)
    placed = 0
    while ready:
        current = ready.pop(0)
        placed += 1
        for step_id, parents in remaining.items():
            if current in parents:
                parents.remove(current)
                if not parents and step_id not in ready:
                    ready.append(step_id)
                    ready.sort()
    if placed != len(steps):
        raise ValueError("requires/actor order creates a cycle in the schedule graph")
    return before


def _count_orders(
    before: Mapping[str, set[str]], actors_ids: Mapping[str, Sequence[str]], cap: int = 200_000
) -> int | None:
    actor_names = sorted(actors_ids)
    lengths = tuple(len(actors_ids[name]) for name in actor_names)
    if len(actor_names) == 1:
        return 1
    import sys

    # The cached walk can consume two recursion slots per step on CPython.
    depth = 2 * sum(lengths) + 100
    previous_limit = sys.getrecursionlimit()
    if depth > previous_limit:
        sys.setrecursionlimit(depth)
    try:
        return _count_walk(before, actors_ids, actor_names, lengths, cap)
    finally:
        if depth > previous_limit:
            sys.setrecursionlimit(previous_limit)


def _count_walk(
    before: Mapping[str, set[str]],
    actors_ids: Mapping[str, Sequence[str]],
    actor_names: Sequence[str],
    lengths: tuple[int, ...],
    cap: int,
) -> int | None:
    @functools.cache
    def walk(positions: tuple[int, ...]) -> int:
        if all(positions[i] >= lengths[i] for i in range(len(actor_names))):
            return 1
        placed = {
            actors_ids[name][j]
            for i, name in enumerate(actor_names)
            for j in range(positions[i])
        }
        total = 0
        for number, actor in enumerate(actor_names):
            index = positions[number]
            if index >= lengths[number]:
                continue
            step_id = actors_ids[actor][index]
            if not before[step_id].issubset(placed):
                continue
            nxt = list(positions)
            nxt[number] += 1
            total += walk(tuple(nxt))
            if total > cap:
                return cap + 1
        return total

    count = walk(tuple(0 for _ in actor_names))
    return None if count > cap else count


def _enumerate_orders(
    before: Mapping[str, set[str]],
    actors_ids: Mapping[str, Sequence[str]],
    limit: int,
) -> list[tuple[str, ...]]:
    actor_names = sorted(actors_ids)
    if len(actor_names) == 1:
        return [tuple(actors_ids[actor_names[0]])] if limit > 0 else []
    lengths = tuple(len(actors_ids[name]) for name in actor_names)
    import sys

    depth = sum(lengths) + 100
    previous_limit = sys.getrecursionlimit()
    if depth > previous_limit:
        sys.setrecursionlimit(depth)
    try:
        return _enumerate_walk(before, actors_ids, actor_names, lengths, limit)
    finally:
        if depth > previous_limit:
            sys.setrecursionlimit(previous_limit)


def _enumerate_walk(
    before: Mapping[str, set[str]],
    actors_ids: Mapping[str, Sequence[str]],
    actor_names: Sequence[str],
    lengths: tuple[int, ...],
    limit: int,
) -> list[tuple[str, ...]]:
    orders: list[tuple[str, ...]] = []
    current: list[str] = []
    placed: set[str] = set()

    def walk(positions: tuple[int, ...]) -> None:
        if len(orders) >= limit:
            return
        if all(positions[i] >= lengths[i] for i in range(len(actor_names))):
            orders.append(tuple(current))
            return
        for number, actor in enumerate(actor_names):
            index = positions[number]
            if index >= lengths[number]:
                continue
            step_id = actors_ids[actor][index]
            if not before[step_id].issubset(placed):
                continue
            nxt = list(positions)
            nxt[number] += 1
            current.append(step_id)
            placed.add(step_id)
            walk(tuple(nxt))
            placed.remove(step_id)
            current.pop()
            if len(orders) >= limit:
                return

    walk(tuple(0 for _ in actor_names))
    return orders


def _cleanup_branch(client, branch_id: str, copies: list[str], errors: list[str]) -> None:
    if not _cleanup(client, branch_id, disks="none"):
        errors.append(f"machine {branch_id} still present")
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


def validate_schedule_spec(
    actors: Mapping[str, Sequence[Mapping[str, Any]]],
    invariant: Mapping[str, Any],
    requires: Sequence[Sequence[str]] = (),
    *,
    order: Sequence[str] | None = None,
) -> dict[str, ScheduleStep]:
    """Validate a scenario without touching a cluster."""
    validate_invariant(invariant)
    steps = _parse_actors(actors)
    actor_order = {
        actor: [
            str(raw.get("id") or f"{actor}.{index}")
            for index, raw in enumerate(actors[actor], 1)
        ]
        for actor in sorted(actors)
    }
    before = _edges(steps, actor_order, requires)
    if order is not None:
        if len(order) != len(steps) or set(order) != set(before):
            raise ValueError("replay order must list every step id exactly once")
        placed: set[str] = set()
        for step_id in order:
            if not before[step_id].issubset(placed):
                raise ValueError(f"replay order is not legal at step {step_id!r}")
            placed.add(step_id)
    return {step.id: step for step in steps}


def validate_schedule_limits(max_forks: int, max_points: int) -> None:
    if isinstance(max_forks, bool) or not isinstance(max_forks, int) or max_forks < 1:
        raise ValueError("max_forks must be an integer >= 1")
    if isinstance(max_points, bool) or not isinstance(max_points, int) or max_points < 0:
        raise ValueError("max_points must be an integer >= 0")


def explore_schedules(
    client,
    actors: Mapping[str, Sequence[Mapping[str, Any]]],
    invariant: Mapping[str, Any],
    *,
    from_: str | models.Machine,
    requires: Sequence[Sequence[str]] = (),
    max_forks: int = 32,
    max_points: int = 0,
    timeout: float | None = None,
    on_outcome: Callable[[ScheduleOutcome], None] | None = None,
) -> ScheduleReport:
    """Enumerate and execute legal actor interleavings on warm forks.

    ``from_`` is a running machine (a root point is captured and released) or
    an existing point id (borrowed and left untouched). ``max_forks`` bounds
    complete schedules executed; ``max_points`` bounds cached prefix points.
    """
    validate_schedule_limits(max_forks, max_points)
    validate_invariant(invariant)
    steps = _parse_actors(actors)
    by_id = {step.id: step for step in steps}
    actor_order = {
        actor: [
            str(raw.get("id") or f"{actor}.{index}")
            for index, raw in enumerate(actors[actor], 1)
        ]
        for actor in sorted(actors)
    }
    before = _edges(steps, actor_order, requires)
    total_legal = _count_orders(before, actor_order)
    all_orders = _enumerate_orders(before, actor_order, max_forks + 1)
    orders = all_orders[:max_forks]
    complete = len(all_orders) <= max_forks or (
        total_legal is not None and len(orders) == total_legal
    )
    if complete and total_legal is None:
        total_legal = len(orders)

    # Choose shared prefixes to cache as memory points, scored by saved work.
    prefix_value: Counter[tuple[str, ...]] = Counter()
    for order in orders:
        for length in range(1, len(order)):
            prefix_value[order[:length]] += 1
    candidates = [
        (count * len(prefix), prefix)
        for prefix, count in prefix_value.items()
        if count >= 2
    ]
    candidates.sort(key=lambda item: (-item[0], -len(item[1]), item[1]))
    wanted = {prefix for _, prefix in candidates[:max_points]}

    begun = time.monotonic()
    errors: list[str] = []
    checkpoint_errors: list[str] = []
    root_id: str
    owned_root = False
    source = from_.id if isinstance(from_, models.Machine) else str(from_)
    if source.startswith("pnt_"):
        root_id = source
        root_point = client.point.ready(root_id, timeout=60.0 if timeout is None else timeout, strict=True)
    else:
        root_point = client.machine.capture(
            source, name="schedules-root", wait=True, timeout=timeout
        )
        root_id = root_point.id
        owned_root = True

    cached_points: dict[tuple[str, ...], str] = {}
    outcomes: list[ScheduleOutcome] = []
    steps_executed = 0
    cache_hits = 0
    try:
        for order in orders:
            start_index = 0
            used_prefix: tuple[str, ...] = ()
            for length in range(len(order) - 1, 0, -1):
                prefix = order[:length]
                if prefix in cached_points:
                    used_prefix = prefix
                    start_index = length
                    break
            start_point = (
                client.point.get(cached_points[used_prefix])
                if used_prefix
                else root_point
            )
            copies: list[str] = []
            branch = None
            started = time.monotonic()
            status = "invalid"
            text = ""
            run_steps = 0
            try:
                branch = _resume(
                    client, start_point, f"schedules-{len(outcomes)}", timeout, copies
                )
                if used_prefix:
                    cache_hits += 1
                valid = True
                for index in range(start_index, len(order)):
                    step = by_id[order[index]]
                    try:
                        ok, detail = run_action(
                            client, branch.id, step.action, timeout
                        )
                    except VirtaxError as error:
                        ok, detail = False, str(error)
                    run_steps += 1
                    steps_executed += 1
                    if not ok:
                        valid = False
                        text = f"step {step.id} failed: {detail}"
                        break
                    prefix = order[: index + 1]
                    if (
                        prefix in wanted
                        and prefix not in cached_points
                        and len(cached_points) < max_points
                    ):
                        try:
                            point = client.machine.capture(
                                branch.id,
                                name=f"schedules-cp-{len(cached_points)}",
                                wait=True,
                                timeout=timeout,
                            )
                            # The point now owns (freezes) these disks; removing
                            # the branch must not try to delete them.
                            for disk_id in point.disks.values():
                                if disk_id in copies:
                                    copies.remove(disk_id)
                            cached_points[prefix] = point.id
                        except VirtaxError as error:
                            checkpoint_errors.append(f"checkpoint {prefix}: {error}")
                if valid:
                    try:
                        checked_ok, text = evaluate_invariant(
                            client, branch.id, invariant, timeout
                        )
                    except (EvidenceMissing, VirtaxError, ValueError) as error:
                        status = "invalid"
                        text = f"invariant unavailable: {error}"
                    else:
                        status = "pass" if checked_ok else "fail"
            finally:
                seconds = time.monotonic() - started
                if branch is not None:
                    _cleanup_branch(client, branch.id, copies, errors)
                else:
                    for copy_id in copies:
                        _remove_disk_quietly(client, copy_id)
            outcome = ScheduleOutcome(
                order=order,
                status=status,
                text=text,
                seconds=seconds,
                steps_run=run_steps,
                prefix_used=used_prefix,
            )
            outcomes.append(outcome)
            if on_outcome is not None:
                on_outcome(outcome)
    finally:
        for point_id in cached_points.values():
            _cleanup_point(client, point_id, errors)
        if owned_root:
            _cleanup_point(client, root_id, errors)

    pass_outcomes = [o for o in outcomes if o.status == "pass"]
    failed = [o for o in outcomes if o.status == "fail"]
    invalid = [o for o in outcomes if o.status == "invalid"]

    witness: dict[str, Any] | None = None
    if failed:
        chosen = sorted(failed, key=lambda o: o.order)[0]
        witness = {
            "order": list(chosen.order),
            "text": chosen.text[:400],
            "seconds": round(chosen.seconds, 6),
        }
    swap: dict[str, Any] | None = None
    by_order = {o.order: o for o in outcomes}
    for passing in sorted(pass_outcomes, key=lambda o: o.order):
        for index in range(len(passing.order) - 1):
            first, second = passing.order[index], passing.order[index + 1]
            if first == second:
                continue
            swapped = (
                *passing.order[:index], second, first, *passing.order[index + 2 :]
            )
            other = by_order.get(swapped)
            if other is not None and other.status == "fail":
                swap = {
                    "index": index,
                    "pass_order": list(passing.order),
                    "fail_order": list(other.order),
                    "pass_text": passing.text[:400],
                    "fail_text": other.text[:400],
                }
                break
        if swap is not None:
            break

    if failed:
        status = "violation"
    elif outcomes and not pass_outcomes and len(invalid) == len(outcomes):
        status = "invalid"
    elif not complete:
        status = "incomplete"
    elif pass_outcomes and not failed and not invalid:
        status = "all-pass"
    else:
        status = "incomplete"
    unknown = None if total_legal is None else total_legal - len(outcomes)
    return ScheduleReport(
        status=status,
        complete=complete,
        total_legal=total_legal,
        checked=len(outcomes),
        pass_count=len(pass_outcomes),
        fail_count=len(failed),
        invalid_count=len(invalid),
        unknown=unknown,
        steps_executed=steps_executed,
        cache_hits=cache_hits,
        checkpoints=tuple(cached_points.keys()),
        witness=witness,
        swap=swap,
        outcomes=tuple(outcomes),
        max_forks=max_forks,
        max_points=max_points,
        seconds=time.monotonic() - begun,
        cleanup_ok=not errors,
        cleanup_errors=tuple(errors),
        checkpoint_errors=tuple(checkpoint_errors),
        warnings=(
            "prefix checkpoints may include before-capture hook side effects; "
            "replay the witness and passing neighbor from the same root without cache to verify",
        ) if cache_hits else (),
    )


@dataclass(frozen=True)
class ReplayResult:
    order: tuple[str, ...]
    status: str
    text: str
    reproduced: bool
    seconds: float
    cleanup_ok: bool = True
    cleanup_errors: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "order": list(self.order),
            "status": self.status,
            "text": self.text[:400],
            "reproduced": self.reproduced,
            "seconds": round(self.seconds, 6),
            "cleanup_ok": self.cleanup_ok,
            "cleanup_errors": list(self.cleanup_errors),
        }


def replay_schedule(
    client,
    actors: Mapping[str, Sequence[Mapping[str, Any]]],
    invariant: Mapping[str, Any],
    order: Sequence[str],
    *,
    from_: str | models.Machine,
    requires: Sequence[Sequence[str]] = (),
    timeout: float | None = None,
) -> ReplayResult:
    """Replay one explicit schedule from a fresh fork and evaluate the invariant."""
    wanted = tuple(str(item) for item in order)
    by_id = validate_schedule_spec(actors, invariant, requires, order=wanted)

    begun = time.monotonic()
    errors: list[str] = []
    source = from_.id if isinstance(from_, models.Machine) else str(from_)
    if source.startswith("pnt_"):
        point = client.point.ready(source, timeout=60.0 if timeout is None else timeout, strict=True)
        owned_point = None
    else:
        owned_point = client.machine.capture(
            source, name="schedules-replay-root", wait=True, timeout=timeout
        )
        point = owned_point
    copies: list[str] = []
    branch = None
    status = "invalid"
    text = ""
    try:
        branch = _resume(client, point, "schedules-replay", timeout, copies)
        valid = True
        for step_id in wanted:
            try:
                ok, detail = run_action(
                    client, branch.id, by_id[step_id].action, timeout
                )
            except VirtaxError as error:
                ok, detail = False, str(error)
            if not ok:
                valid = False
                text = f"step {step_id} failed: {detail}"
                break
        if valid:
            try:
                passed, text = evaluate_invariant(client, branch.id, invariant, timeout)
            except (EvidenceMissing, VirtaxError, ValueError) as error:
                status = "invalid"
                text = f"invariant unavailable: {error}"
            else:
                status = "pass" if passed else "fail"
    finally:
        if branch is not None:
            _cleanup_branch(client, branch.id, copies, errors)
        if owned_point is not None:
            _cleanup_point(client, owned_point.id, errors)
    return ReplayResult(
        order=wanted,
        status=status,
        text=text,
        reproduced=status == "fail",
        seconds=time.monotonic() - begun,
        cleanup_ok=not errors,
        cleanup_errors=tuple(errors),
    )


__all__ = [
    "ReplayResult",
    "ScheduleOutcome",
    "ScheduleReport",
    "ScheduleStep",
    "explore_schedules",
    "replay_schedule",
    "validate_schedule_limits",
    "validate_schedule_spec",
]
