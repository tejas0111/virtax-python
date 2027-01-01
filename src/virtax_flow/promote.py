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
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from typing import Any

from . import models
from .errors import Failure, VirtaxError
from .speculate import Outcome, _command_timeout, _run

PlanOutcome = Outcome
Target = tuple[str, str, int]


def _target(port: models.PublicPort) -> Target | None:
    if port.to is None:
        return None
    if port.net is None or port.inside is None:
        raise ValueError(f"incomplete target for port {port.id}")
    return port.to, port.net, port.inside


def _verify_route(port: models.PublicPort, expected: Target | None) -> None:
    actual = _target(port)
    if actual != expected:
        raise RuntimeError(f"port {port.id} targets {actual}, expected {expected}")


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
    original_target: Target | None
    committed: bool = False
    points: tuple[str, ...] = ()
    _finalizing: bool = field(default=False, init=False)
    _rolled_back: bool = field(default=False, init=False)
    _rollback_task: asyncio.Task | None = field(default=None, init=False, repr=False)

    @property
    def candidate_target(self) -> Target:
        return self.branch.id, self.net, self.inside

    def _incomplete(self, action: str, error: Exception, reason: str = "") -> VirtaxError:
        return VirtaxError(Failure(
            "conflict", f"canary-{action}-incomplete",
            f"{reason + '; ' if reason else ''}{action} incomplete: {error}; "
            f"check port {self.port}, production {self.production.id}, candidate {self.branch.id}",
            {"port": self.port, "production": self.production.id, "candidate": self.branch.id,
             "original_target": self.original_target, "points": self.points},
        ))

    def _rejected(self, reason: str) -> VirtaxError:
        return VirtaxError(Failure(
            "conflict", "canary-rejected", reason, {"restored_target": self.original_target}
        ))

    def rollback(self, reason: str = "") -> None:
        """Restore our route and remove the branch; preserve resources on conflict.

        The port API has no compare-and-swap: callers must serialize route
        changes during this operation. Refuse an already-observed external move.
        """
        if self.committed or self._rolled_back or self._finalizing:
            return
        self._finalizing = True
        try:
            current = self.client.port.get(self.port)
            if _target(current) != self.original_target:
                _verify_route(current, self.candidate_target)
                restored = self.client.port.point(self.port, to=self.original_target)
                _verify_route(restored, self.original_target)
        except BaseException as error:
            self._finalizing = False
            if not isinstance(error, Exception):
                raise
            raise self._incomplete("rollback", error, reason) from error
        try:
            failures = []
            try:
                self.client.machine.stop(self.branch.id)
            except Exception as error:
                if not isinstance(error, VirtaxError) or error.code != "no-such-machine":
                    failures.append(error)
            # A lost stop reply is recoverable, but never remove resources if
            # shutdown cannot be confirmed (unless the branch is already gone).
            try:
                self.client.machine.until(self.branch.id, "stopped", timeout=60)
            except VirtaxError as error:
                if error.code != "no-such-machine":
                    raise
            try:
                self.client.machine.remove(self.branch.id, disks="all")
            except VirtaxError as error:
                if error.code != "no-such-machine":
                    raise
            for point_id in reversed(self.points):
                try:
                    self.client.point.remove(point_id)
                except Exception as error:
                    if not isinstance(error, VirtaxError) or error.code != "no-such-point":
                        failures.append(error)
            if failures:
                raise failures[0]
        except BaseException as error:
            self._finalizing = False
            if not isinstance(error, Exception):
                raise
            raise self._incomplete("cleanup", error, reason) from error
        self._rolled_back = True

    def commit(self) -> None:
        """Promote the branch to production by removing the old machine.

        Once retirement starts, never automatically route back to a machine
        that may already be stopped or gone. Only mark a full success committed.
        """
        if self._finalizing:
            raise RuntimeError("promotion already finalized or awaiting recovery")
        self._finalizing = True
        try:
            _verify_route(self.client.port.get(self.port), self.candidate_target)
            self.client.machine.stop(self.production.id)
            self.client.machine.until(self.production.id, "stopped", timeout=60)
            # The point freezes the old machine's disk; release it before
            # removing that machine.
            for point_id in reversed(self.points):
                self.client.point.remove(point_id)
            self.client.machine.remove(self.production.id, disks="all")
        except Exception as error:
            raise self._incomplete("commit", error) from error
        self.committed = True

    async def arollback(self, reason: str = "") -> None:
        """Roll back, joining owned teardown before propagating cancellation."""
        if self._rollback_task is not None:
            await _finish_cleanup(self._rollback_task)
            return
        if self.committed or self._rolled_back:
            return
        if self._finalizing:
            raise RuntimeError("promotion already finalized or awaiting recovery")
        self._finalizing = True
        task = asyncio.create_task(self._arollback(reason))
        self._rollback_task = task
        try:
            await _finish_cleanup(task)
        finally:
            if task.done():
                self._rollback_task = None

    async def _arollback(self, reason: str) -> None:
        self._finalizing = True
        try:
            current = await self.client.port.get(self.port)
            if _target(current) != self.original_target:
                _verify_route(current, self.candidate_target)
                restored = await self.client.port.point(self.port, to=self.original_target)
                _verify_route(restored, self.original_target)
        except BaseException as error:
            self._finalizing = False
            if not isinstance(error, Exception):
                raise
            raise self._incomplete("rollback", error, reason) from error
        try:
            failures = []
            try:
                await self.client.machine.stop(self.branch.id)
            except Exception as error:
                if not isinstance(error, VirtaxError) or error.code != "no-such-machine":
                    failures.append(error)
            try:
                await self.client.machine.until(self.branch.id, "stopped", timeout=60)
            except VirtaxError as error:
                if error.code != "no-such-machine":
                    raise
            try:
                await self.client.machine.remove(self.branch.id, disks="all")
            except VirtaxError as error:
                if error.code != "no-such-machine":
                    raise
            for point_id in reversed(self.points):
                try:
                    await self.client.point.remove(point_id)
                except Exception as error:
                    if not isinstance(error, VirtaxError) or error.code != "no-such-point":
                        failures.append(error)
            if failures:
                raise failures[0]
        except BaseException as error:
            self._finalizing = False
            if not isinstance(error, Exception):
                raise
            raise self._incomplete("cleanup", error, reason) from error
        self._rolled_back = True

    async def acommit(self) -> None:
        """The async form of :meth:`commit`."""
        if self._finalizing:
            raise RuntimeError("promotion already finalized or awaiting recovery")
        self._finalizing = True
        try:
            _verify_route(await self.client.port.get(self.port), self.candidate_target)
            await self.client.machine.stop(self.production.id)
            await self.client.machine.until(self.production.id, "stopped", timeout=60)
            for point_id in reversed(self.points):
                await self.client.point.remove(point_id)
            await self.client.machine.remove(self.production.id, disks="all")
        except Exception as error:
            raise self._incomplete("commit", error) from error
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


def _promotion(client, production, branch, given, net, inside, made) -> Promotion:
    return Promotion(
        client=client, production=production, branch=branch, port=given.id,
        net=net or given.net or "eth0", inside=inside or given.inside or 80,
        url=given.url, original_target=_target(given), points=_points(made),
    )


@contextmanager
def _pending_promotion(owned: list[Promotion]):
    """Keep ownership if branches teardown fails before canary can return."""
    try:
        yield
    except BaseException:
        for promotion in owned:
            promotion.rollback("canary interrupted before ownership transfer")
        raise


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

    owned: list[Promotion] = []
    with _pending_promotion(owned), client.machine.branches(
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
        promotion = _promotion(
            client, production, winner.branch, client.port.get(port), net, inside, made
        )
        owned.append(promotion)
        keep.add(winner.branch.id)

    try:
        routed = client.port.point(promotion.port, to=promotion.candidate_target)
        _verify_route(routed, promotion.candidate_target)
        if probe(promotion.url):
            return promotion
    except BaseException as error:
        promotion.rollback(str(error))
        if not isinstance(error, Exception):
            raise
        raise promotion._rejected(str(error)) from error
    reason = "the probe rejected the branch"
    promotion.rollback(reason)
    raise promotion._rejected(reason)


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


@asynccontextmanager
async def _joined_branches(manager):
    """Finish context teardown before propagating parent cancellation."""
    made = await manager.__aenter__()
    try:
        yield made
    finally:
        import sys

        await _finish_cleanup(manager.__aexit__(*sys.exc_info()))


async def _finish_cleanup(awaitable):
    """Shield and join owned cleanup, even if cancellation is repeated."""
    cleanup = asyncio.ensure_future(awaitable)
    interrupted = False
    while not cleanup.done():
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError:
            interrupted = True
    result = cleanup.result()
    if interrupted:
        raise asyncio.CancelledError
    return result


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
    keep: set[str] = set()
    command_timeout = _command_timeout(timeout, plan_timeout)

    async def attempt(label: str, plan: list[str], branch) -> Outcome:
        began = time.monotonic()
        result, error = await _arun(client, branch, plan, command_timeout, verify)
        return Outcome(
            plan=label, branch=branch, seconds=time.monotonic() - began,
            result=result, error=error,
        )

    promotion = None
    try:
        async with _joined_branches(client.machine.branches(
            production.id, count=len(plans), name=name, timeout=timeout, keep=keep
        )) as made:
            tasks = [
                asyncio.create_task(attempt(label, plan, branch))
                for (label, plan), branch in zip(plans.items(), made, strict=True)
            ]
            try:
                done, _pending = await asyncio.wait(tasks, timeout=plan_timeout)
            finally:
                # Parent cancellation must stop and join plans before branches()
                # can tear down the guests on which those plans are still running.
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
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
            promotion = _promotion(
                client, production, winner.branch, await client.port.get(port), net, inside, made
            )
            keep.add(winner.branch.id)
    except BaseException:
        if promotion is not None:
            await _finish_cleanup(
                promotion.arollback("canary interrupted before ownership transfer")
            )
        raise

    try:
        routed = await client.port.point(promotion.port, to=promotion.candidate_target)
        _verify_route(routed, promotion.candidate_target)
        passed = probe(promotion.url)
        if inspect.isawaitable(passed):
            passed = await passed
        if passed:
            return promotion
    except BaseException as error:
        await promotion.arollback(str(error))
        if not isinstance(error, Exception):
            raise
        raise promotion._rejected(str(error)) from error
    reason = "the probe rejected the branch"
    await promotion.arollback(reason)
    raise promotion._rejected(reason)
