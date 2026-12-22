"""Speculative execution on virtax.

One machine, many futures: fork it, run a plan in each branch, keep the one
that wins, and throw the rest away. This is the workflow points exist for
and nothing else can do cheaply, because each branch resumes from the same
running memory instead of booting.

    from virtax.speculate import explore, race

    # Try three migrations from the same running state.
    with explore(client, machine.id, {
        "a": ["sh", "-c", "migrate --variant a"],
        "b": ["sh", "-c", "migrate --variant b"],
        "c": ["sh", "-c", "migrate --variant c"],
    }) as run:
        winner = run.best()          # the fastest branch that succeeded
        print(winner.plan, winner.seconds)

    # Or race them and keep the first success.
    winner = race(client, machine.id, {"a": [...], "b": [...]})
"""

from __future__ import annotations

import asyncio
import inspect
import queue
import threading
import time
from collections.abc import AsyncIterator, Callable, Iterator, Mapping, Sequence
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field

from . import models
from .errors import VirtaxError

Plan = Sequence[str] | Callable[[models.Machine], models.ExecResult]


@dataclass(frozen=True)
class Outcome:
    """What one branch did."""

    plan: str
    branch: models.Machine
    seconds: float
    result: models.ExecResult | None = None
    error: VirtaxError | None = None

    @property
    def ok(self) -> bool:
        return self.error is None and self.result is not None and self.result.ok

    @property
    def text(self) -> str:
        return self.result.text if self.result is not None else str(self.error)


@dataclass
class Exploration:
    """Every branch of one speculative run, with the machines kept alive."""

    branches: list[models.Machine]
    outcomes: list[Outcome] = field(default_factory=list)

    def best(self, key: Callable[[Outcome], float] | None = None) -> Outcome | None:
        """The winning branch: a success if any, the fastest by default."""
        succeeded = [each for each in self.outcomes if each.ok]
        pool = succeeded or self.outcomes
        if not pool:
            return None
        return min(pool, key=key or (lambda each: each.seconds))

    @property
    def winner(self) -> Outcome | None:
        return self.best()

    def of(self, plan: str) -> Outcome | None:
        return next((each for each in self.outcomes if each.plan == plan), None)


def _run(client, branch: models.Machine, plan: Plan) -> tuple[models.ExecResult | None, VirtaxError | None]:
    try:
        if callable(plan):
            return plan(branch), None
        return client.machine.exec(branch.id, plan), None
    except VirtaxError as error:
        return None, error


@contextmanager
def explore(
    client,
    machine: str,
    plans: Mapping[str, Plan],
    *,
    name: str | None = None,
    timeout: float | None = None,
) -> Iterator[Exploration]:
    """Fork ``machine`` once per plan, run each, and yield the outcomes.

    The branches are removed when the block ends; the point they came from
    stays until you remove it.
    """
    if not plans:
        raise ValueError("give at least one plan")
    with client.machine.branches(
        machine, count=len(plans), name=name, timeout=timeout
    ) as made:
        run = Exploration(branches=list(made))
        for (label, plan), branch in zip(plans.items(), made, strict=True):
            began = time.monotonic()
            result, error = _run(client, branch, plan)
            run.outcomes.append(
                Outcome(
                    plan=label,
                    branch=branch,
                    seconds=time.monotonic() - began,
                    result=result,
                    error=error,
                )
            )
        yield run


def race(
    client,
    machine: str,
    plans: Mapping[str, Plan],
    *,
    name: str | None = None,
    timeout: float | None = None,
) -> Outcome | None:
    """Run every plan at once and answer the fastest success.

    The branches are removed before it returns.
    """
    if not plans:
        raise ValueError("give at least one plan")
    with client.machine.branches(
        machine, count=len(plans), name=name, timeout=timeout
    ) as made:
        answers: queue.Queue[Outcome] = queue.Queue()

        def attempt(label: str, plan: Plan, branch: models.Machine) -> None:
            began = time.monotonic()
            try:
                if callable(plan):
                    result, error = plan(branch), None
                else:
                    result = client.machine.exec(branch.id, plan, timeout=timeout)
                    error = None
            except VirtaxError as caught:
                result, error = None, caught
            answers.put(
                Outcome(
                    plan=label,
                    branch=branch,
                    seconds=time.monotonic() - began,
                    result=result,
                    error=error,
                )
            )

        threads = [
            threading.Thread(target=attempt, args=(label, plan, branch), daemon=True)
            for (label, plan), branch in zip(plans.items(), made, strict=True)
        ]
        for thread in threads:
            thread.start()
        # Wait for every command: a branch must never be removed under a
        # running thread. The timeout is on each command, above.
        for thread in threads:
            thread.join()
        outcomes: list[Outcome] = []
        while True:
            try:
                outcomes.append(answers.get_nowait())
            except queue.Empty:
                break
        succeeded = [each for each in outcomes if each.ok]
        pool = succeeded or outcomes
        return min(pool, key=lambda each: each.seconds) if pool else None


@asynccontextmanager
async def aexplore(
    client,
    machine: str,
    plans: Mapping[str, Plan],
    *,
    name: str | None = None,
    timeout: float | None = None,
) -> AsyncIterator[Exploration]:
    """The async form of :func:`explore` (a plan may be a coroutine function)."""
    if not plans:
        raise ValueError("give at least one plan")
    async with client.machine.branches(
        machine, count=len(plans), name=name, timeout=timeout
    ) as made:
        run = Exploration(branches=list(made))
        for (label, plan), branch in zip(plans.items(), made, strict=True):
            began = time.monotonic()
            result: models.ExecResult | None = None
            error: VirtaxError | None = None
            try:
                if callable(plan):
                    outcome = plan(branch)
                    result = await outcome if inspect.isawaitable(outcome) else outcome
                else:
                    result = await client.machine.exec(branch.id, plan)
            except VirtaxError as caught:
                error = caught
            run.outcomes.append(
                Outcome(
                    plan=label,
                    branch=branch,
                    seconds=time.monotonic() - began,
                    result=result,
                    error=error,
                )
            )
        yield run


async def arace(
    client,
    machine: str,
    plans: Mapping[str, Plan],
    *,
    name: str | None = None,
    timeout: float | None = None,
) -> Outcome | None:
    """The async form of :func:`race`: every plan at once, the fastest success."""
    if not plans:
        raise ValueError("give at least one plan")
    async with client.machine.branches(
        machine, count=len(plans), name=name, timeout=timeout
    ) as made:

        async def attempt(label: str, plan: Plan, branch: models.Machine) -> Outcome:
            began = time.monotonic()
            result: models.ExecResult | None = None
            error: VirtaxError | None = None
            try:
                if callable(plan):
                    outcome = plan(branch)
                    result = await outcome if inspect.isawaitable(outcome) else outcome
                else:
                    result = await client.machine.exec(branch.id, plan)
            except VirtaxError as caught:
                error = caught
            return Outcome(
                plan=label,
                branch=branch,
                seconds=time.monotonic() - began,
                result=result,
                error=error,
            )

        outcomes = await asyncio.gather(
            *(
                attempt(label, plan, branch)
                for (label, plan), branch in zip(plans.items(), made, strict=True)
            )
        )
        succeeded = [each for each in outcomes if each.ok]
        pool = succeeded or list(outcomes)
        return min(pool, key=lambda each: each.seconds) if pool else None
