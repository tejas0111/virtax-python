"""Blue-green promotion on virtax's memory forks.

    with virtax_flow.canary(client, production.id, plans, port=port.id,
                       probe=lambda url: checks_pass(url)) as promotion:
        print("serving", promotion.branch.name, "at", promotion.url)
        # leaving the block rolls back if commit() was not called

One running machine is forked into N branches, each plan runs in its own
branch, the fastest success takes the public port, and a probe decides whether
to commit or roll back. A rejected probe restores the old machine before the
branch is removed.
"""

from __future__ import annotations

import asyncio
import inspect
import queue
import threading
import time
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from . import models
from .errors import Failure, VirtaxError
from .speculate import Outcome, _command_timeout, _run

PlanOutcome = Outcome


@dataclass
class Promotion:
    """A public port moved to a winning fork, with rollback and commit."""

    client: Any
    production: models.Machine
    branch: models.Machine
    port: str
    net: str
    inside: int
    url: str
    committed: bool = False
    points: tuple[str, ...] = ()

    def _release_points(self) -> None:
        for point_id in reversed(self.points):
            with suppress(VirtaxError):
                self.client.point.remove(point_id)

    async def _arelease_points(self) -> None:
        for point_id in reversed(self.points):
            with suppress(VirtaxError):
                await self.client.point.remove(point_id)

    def rollback(self) -> None:
        """Point the port back to production and remove the winning branch."""
        try:
            self.client.port.point(
                self.port, to=(self.production.id, self.net, self.inside)
            )
        finally:
            # Even if the repoint failed, try to clean up the branch.
            with suppress(VirtaxError):
                self.client.machine.stop(self.branch.id)
            with suppress(VirtaxError):
                self.client.machine.remove(self.branch.id, disks="all")
            self._release_points()

    def commit(self) -> None:
        """Promote the branch to production by removing the old machine.

        Promotion is irreversible once traffic has moved to the branch, so
        ``committed`` is set in ``finally``: rollback will never repoint the
        port at a production machine that may already be stopped or gone. A
        failure while stopping or removing the old machine propagates to the
        caller; traffic is already on the branch, so the caller must finish
        removing the old machine manually rather than rolling back to it.
        """
        try:
            self.client.machine.stop(self.production.id)
            # The point freezes the old machine's disk; release it before
            # removing that machine.
            self._release_points()
            self.client.machine.remove(self.production.id, disks="all")
        finally:
            self.committed = True

    async def arollback(self) -> None:
        """The async form of :meth:`rollback`."""
        try:
            await self.client.port.point(
                self.port, to=(self.production.id, self.net, self.inside)
            )
        finally:
            with suppress(VirtaxError):
                await self.client.machine.stop(self.branch.id)
            with suppress(VirtaxError):
                await self.client.machine.remove(self.branch.id, disks="all")
            await self._arelease_points()

    async def acommit(self) -> None:
        """The async form of :meth:`commit`."""
        try:
            await self.client.machine.stop(self.production.id)
            await self._arelease_points()
            await self.client.machine.remove(self.production.id, disks="all")
        finally:
            self.committed = True

    def __enter__(self) -> Promotion:
        return self

    def __exit__(self, *exc: object) -> None:
        if not self.committed:
            self.rollback()

    async def __aenter__(self) -> Promotion:
        return self

    async def __aexit__(self, *exc: object) -> None:
        if not self.committed:
            await self.arollback()


def canary(
    client,
    machine: str,
    plans: dict[str, list[str]],
    *,
    port: str,
    probe,
    net: str | None = None,
    inside: int | None = None,
    name: str | None = None,
    timeout: float | None = None,
    plan_timeout: float | None = 600.0,
    verify=None,
) -> Promotion:
    """Fork, try every plan, route the winner to ``port``, and probe it.

    ``probe(url)`` is called after the port is pointed at the winner. A falsy
    return or an exception rolls back; otherwise a :class:`Promotion` is
    returned. Use ``with ... as promotion`` to roll back automatically unless
    ``promotion.commit()`` is called.
    """
    if not plans:
        raise ValueError("give at least one plan")
    production = client.machine.get(machine)
    given = client.port.get(port)
    target_net = net or given.net or "eth0"
    target_inside = inside or given.inside or 80
    keep: set[str] = set()
    answers: queue.Queue[Outcome] = queue.Queue()

    command_timeout = _command_timeout(timeout, plan_timeout)
    cancel = threading.Event()

    def attempt(label: str, plan: list[str], branch: models.Machine) -> None:
        began = time.monotonic()
        result, error = _run(client, branch, plan, command_timeout, verify, cancel)
        answers.put(
            Outcome(
                plan=label,
                branch=branch,
                seconds=time.monotonic() - began,
                result=result,
                error=error,
            )
        )

    with client.machine.branches(
        production.id, count=len(plans), name=name, timeout=timeout, keep=keep
    ) as made:
        threads = [
            threading.Thread(target=attempt, args=(label, plan, branch), daemon=True)
            for (label, plan), branch in zip(plans.items(), made, strict=True)
        ]
        began = time.monotonic()
        for thread in threads:
            thread.start()
        deadline = began + (plan_timeout if plan_timeout is not None else 600.0)
        for thread in threads:
            thread.join(timeout=max(0.0, deadline - time.monotonic()))
        if any(thread.is_alive() for thread in threads):
            cancel.set()
            for thread in threads:
                thread.join(timeout=1.0)
        outcomes = []
        while not answers.empty():
            outcomes.append(answers.get_nowait())
        answered = {each.plan for each in outcomes}
        for (label, _plan), branch in zip(plans.items(), made, strict=True):
            if label not in answered:
                outcomes.append(
                    Outcome(
                        plan=label,
                        branch=branch,
                        seconds=time.monotonic() - began,
                        error=RuntimeError("the plan did not finish before the deadline"),
                    )
                )
        successes = [each for each in outcomes if each.ok]
        if not successes:
            raise VirtaxError(
                Failure("conflict", "no-successful-branch", "every plan failed")
            )
        winner = min(successes, key=lambda each: each.seconds)
        keep.add(winner.branch.id)

    try:
        client.port.point(port, to=(winner.branch.id, target_net, target_inside))
        passed = probe(given.url)
    except Exception as error:
        passed = False
        reason = str(error)
    else:
        reason = "the probe rejected the branch"
    if not passed:
        Promotion(
            client=client,
            production=production,
            branch=winner.branch,
            port=port,
            net=target_net,
            inside=target_inside,
            url=given.url,
            points=_points(made),
        ).rollback()
        raise VirtaxError(Failure("conflict", "canary-rejected", reason))
    return Promotion(
        client=client,
        production=production,
        branch=winner.branch,
        port=port,
        net=target_net,
        inside=target_inside,
        url=given.url,
        points=_points(made),
    )


def _points(made: Any) -> tuple[str, ...]:
    """Point ids attached to a `branches()` yield (empty on older clients)."""
    return tuple(getattr(made, "points", ()))


async def _arun(client, branch, plan, timeout, verify=None):
    try:
        result = await client.machine.exec(branch.id, plan, timeout=timeout)
        if verify is not None:
            ok = verify(branch)
            if inspect.isawaitable(ok):
                ok = await ok
            if not result.ok or not ok:
                return result, RuntimeError("the branch failed verification")
        return result, None
    except Exception as error:
        return None, error


async def acanary(
    client,
    machine: str,
    plans: dict[str, list[str]],
    *,
    port: str,
    probe,
    net: str | None = None,
    inside: int | None = None,
    name: str | None = None,
    timeout: float | None = None,
    plan_timeout: float | None = 600.0,
    verify=None,
) -> Promotion:
    """The async form of :func:`canary`; call ``await promotion.acommit()``.

    ``probe`` may be a coroutine function or a regular callable. Leaving
    ``async with`` without calling ``acommit()`` rolls back via ``arollback()``.
    """
    if not plans:
        raise ValueError("give at least one plan")
    production = await client.machine.get(machine)
    given = await client.port.get(port)
    target_net = net or given.net or "eth0"
    target_inside = inside or given.inside or 80
    keep: set[str] = set()
    command_timeout = _command_timeout(timeout, plan_timeout)

    async def attempt(label: str, plan: list[str], branch) -> Outcome:
        began = time.monotonic()
        result, error = await _arun(client, branch, plan, command_timeout, verify)
        return Outcome(
            plan=label, branch=branch, seconds=time.monotonic() - began,
            result=result, error=error,
        )

    async with client.machine.branches(
        production.id, count=len(plans), name=name, timeout=timeout, keep=keep
    ) as made:
        tasks = [
            asyncio.create_task(attempt(label, plan, branch))
            for (label, plan), branch in zip(plans.items(), made, strict=True)
        ]
        done, pending = await asyncio.wait(tasks, timeout=plan_timeout)
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        outcomes = [task.result() for task in done if not task.cancelled()
                    and task.exception() is None]
        answered = {each.plan for each in outcomes}
        for (label, _plan), branch in zip(plans.items(), made, strict=True):
            if label not in answered:
                outcomes.append(
                    Outcome(
                        plan=label, branch=branch, seconds=plan_timeout or 600.0,
                        error=RuntimeError("the plan did not finish before the deadline"),
                    )
                )
        successes = [each for each in outcomes if each.ok]
        if not successes:
            raise VirtaxError(
                Failure("conflict", "no-successful-branch", "every plan failed")
            )
        winner = min(successes, key=lambda each: each.seconds)
        keep.add(winner.branch.id)

    promotion = Promotion(
        client=client, production=production, branch=winner.branch,
        port=port, net=target_net, inside=target_inside, url=given.url,
        points=_points(made),
    )
    try:
        await client.port.point(port, to=(winner.branch.id, target_net, target_inside))
        passed = probe(given.url)
        if inspect.isawaitable(passed):
            passed = await passed
    except Exception as error:
        passed, reason = False, str(error)
    else:
        reason = "the probe rejected the branch"
    if not passed:
        await promotion.arollback()
        raise VirtaxError(Failure("conflict", "canary-rejected", reason))
    return promotion
