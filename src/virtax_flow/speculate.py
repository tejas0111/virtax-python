"""Speculative execution on virtax.

One machine, many futures: fork it, run a plan in each branch, keep the one
that wins, and throw the rest away. This is the workflow points exist for
because each branch can resume from the same running memory point instead of
booting (a capability virtax provides, not invented here).

    from virtax_flow.speculate import explore, race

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
import warnings
from collections.abc import AsyncIterator, Callable, Iterator, Mapping, Sequence
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field, replace
from typing import Any

from . import models
from .errors import MissingError, VirtaxError

Plan = Sequence[str] | Callable[[models.Machine], models.ExecResult]


@dataclass(frozen=True)
class Outcome:
    """What one branch did."""

    plan: str
    branch: models.Machine
    seconds: float
    result: models.ExecResult | None = None
    error: Exception | None = None
    points: tuple[str, ...] = ()  # source point ids when keep_winner=True

    @property
    def ok(self) -> bool:
        if self.error is not None or self.result is None:
            return False
        return bool(getattr(self.result, "ok", False))

    @property
    def text(self) -> str:
        if self.result is None:
            return str(self.error)
        text = getattr(self.result, "text", None)
        errors = getattr(self.result, "error_text", "")
        if text is None:
            return str(self.result)
        return "\n".join(part for part in (text, errors) if part)


@dataclass
class Exploration:
    """Every branch of one speculative run, with the machines kept alive."""

    branches: list[models.Machine]
    outcomes: list[Outcome] = field(default_factory=list)

    def best(self, key: Callable[[Outcome], float] | None = None) -> Outcome | None:
        """The winning branch: a success if any, the fastest by default.

        ``key`` orders the successes. With no success the fastest failure is
        returned, so a key that assumes a result is never called on one that
        has none.
        """
        succeeded = [each for each in self.outcomes if each.ok]
        if succeeded:
            return min(succeeded, key=key or (lambda each: each.seconds))
        if not self.outcomes:
            return None
        return min(self.outcomes, key=lambda each: each.seconds)

    @property
    def winner(self) -> Outcome | None:
        best = self.best()
        return best if best is not None and best.ok else None

    def of(self, plan: str) -> Outcome | None:
        return next((each for each in self.outcomes if each.plan == plan), None)


def _command_timeout(timeout: float | None, plan_timeout: float | None) -> float | None:
    """The deadline to give to an exec call when either bound is set."""
    given = [value for value in (timeout, plan_timeout) if value is not None]
    return min(given) if given else None


def _run(
    client,
    branch: models.Machine,
    plan: Plan,
    timeout: float | None,
    verify=None,
    cancel: threading.Event | None = None,
) -> tuple[models.ExecResult | None, Exception | None]:
    if cancel is not None and cancel.is_set():
        return None, RuntimeError("the plan was cancelled before it finished")
    try:
        if callable(plan):
            result = plan(branch)
        else:
            result = client.machine.exec(branch.id, plan, timeout=timeout)
        if cancel is not None and cancel.is_set():
            return result, RuntimeError("the plan was cancelled before it finished")
        if verify is not None and not result.ok:
            return result, RuntimeError("the plan's command failed")
        if verify is not None and not verify(branch):
            return result, RuntimeError("the branch failed verification")
        return result, None
    except BaseException as error:
        if isinstance(error, Exception):
            return None, error
        return None, RuntimeError(f"{type(error).__name__}: {error}")


async def _run_async(plan: Callable, branch: models.Machine, verify=None):
    """Run a callable plan without blocking the event loop when it is sync."""
    if inspect.iscoroutinefunction(plan):
        result = await plan(branch)
    else:
        outcome = await asyncio.to_thread(plan, branch)
        result = await outcome if inspect.isawaitable(outcome) else outcome
    if verify is not None:
        if hasattr(result, "ok") and not result.ok:
            raise RuntimeError("the plan's command failed")
        verified = verify(branch)
        if inspect.isawaitable(verified):
            verified = await verified
        if not verified:
            raise RuntimeError("the branch failed verification")
    return result


@contextmanager
def explore(
    client,
    machine: str,
    plans: Mapping[str, Plan],
    *,
    name: str | None = None,
    timeout: float | None = None,
    plan_timeout: float | None = 600.0,
    verify=None,
) -> Iterator[Exploration]:
    """Fork ``machine`` once per plan, run each, and yield the outcomes.

    The branches and their point are removed when the block ends. A plan that
    does not finish within ``plan_timeout`` seconds is reported as an error
    outcome rather than hanging the call. ``verify(branch)`` can reject a
    branch whose command succeeded but whose resulting state is wrong. Thread
    cancellation is cooperative: commands receive an exec deadline, and
    callables are signalled to stop before branch cleanup.
    """
    if not plans:
        raise ValueError("give at least one plan")
    with client.machine.branches(
        machine, count=len(plans), name=name, timeout=timeout
    ) as made:
        run = Exploration(branches=list(made))
        answers: dict[str, Outcome] = {}
        lock = threading.Lock()
        cancel = threading.Event()

        command_timeout = _command_timeout(timeout, plan_timeout)

        def attempt(label: str, plan: Plan, branch: models.Machine) -> None:
            began = time.monotonic()
            result, error = _run(client, branch, plan, command_timeout, verify, cancel)
            with lock:
                answers[label] = Outcome(
                    plan=label,
                    branch=branch,
                    seconds=time.monotonic() - began,
                    result=result,
                    error=error,
                )

        threads = [
            threading.Thread(target=attempt, args=(label, plan, branch), daemon=True)
            for (label, plan), branch in zip(plans.items(), made, strict=True)
        ]
        began = time.monotonic()
        for thread in threads:
            thread.start()
        # Bound callable plans by the tighter of `timeout` and `plan_timeout`.
        bound = _command_timeout(timeout, plan_timeout)
        deadline = began + (bound if bound is not None else 600.0)
        for thread in threads:
            thread.join(timeout=max(0.0, deadline - time.monotonic()))
        if any(thread.is_alive() for thread in threads):
            # Signal cooperative cancellation before cleanup removes the
            # branches, and give in-flight commands a short grace to unwind.
            cancel.set()
            for thread in threads:
                thread.join(timeout=1.0)
        with lock:
            run.outcomes = [
                answers.get(label)
                or Outcome(
                    plan=label,
                    branch=branch,
                    seconds=time.monotonic() - began,
                    error=RuntimeError("the plan did not finish before the deadline"),
                )
                for (label, _plan), branch in zip(plans.items(), made, strict=True)
            ]
        yield run


def race(
    client,
    machine: str,
    plans: Mapping[str, Plan],
    *,
    name: str | None = None,
    timeout: float | None = None,
    keep_winner: bool = False,
    plan_timeout: float | None = 600.0,
    verify=None,
) -> Outcome | None:
    """Run every plan at once and answer the first success.

    The losing branches are cancelled, and their commands are waited for to
    unwind before the branches are removed. A plan that is a command runs
    through ``spawn`` so it can be cancelled; a callable is signalled to stop
    cooperatively before branch teardown.
    Every branch is removed when it returns, the winner's too, unless
    ``keep_winner`` is true: then the caller owns the winning machine and its
    source point ids (``winner.points``) and must remove both.
    If all plans fail, the fastest failure is returned without retaining resources.
    """
    if not plans:
        raise ValueError("give at least one plan")
    keep: set[str] = set()
    with client.machine.branches(
        machine, count=len(plans), name=name, timeout=timeout, keep=keep
    ) as made:
        answers: queue.Queue[Outcome] = queue.Queue()
        running: dict[str, object] = {}
        stopping = threading.Event()
        lock = threading.Lock()

        def attempt(label: str, plan: Plan, branch: models.Machine) -> None:
            began = time.monotonic()
            result: models.ExecResult | None = None
            error: Exception | None = None
            try:
                if callable(plan):
                    if stopping.is_set():
                        raise RuntimeError("the plan was cancelled before it finished")
                    result = plan(branch)
                    if stopping.is_set():
                        raise RuntimeError("the plan was cancelled before it finished")
                else:
                    process = client.machine.spawn(
                        branch.id, plan, timeout=_command_timeout(timeout, plan_timeout)
                    )
                    with lock:
                        # A winner may have been found while spawn was still
                        # running: then this process is not in `running` and
                        # the cancel loop cannot see it. Cancel it here.
                        late = stopping.is_set()
                        if not late:
                            running[branch.id] = process
                    if late:
                        process.cancel()
                    process.end()
                    output, errors = bytearray(), bytearray()
                    code: int | None = None
                    signal: str | None = None
                    for written in process.read():
                        which = written.WhichOneof("written")
                        if which == "output":
                            output += written.output
                        elif which == "errors":
                            errors += written.errors
                        elif which == "exited":
                            if written.exited.WhichOneof("exited") == "code":
                                code = written.exited.code
                            else:
                                signal = written.exited.signal
                    result = models.ExecResult(bytes(output), bytes(errors), code, signal)
                if verify is not None:
                    if not result.ok:
                        raise RuntimeError("the plan's command failed")
                    if not verify(branch):
                        raise RuntimeError("the branch failed verification")
            except BaseException as caught:
                # Answer, then let a non-Exception (a KeyboardInterrupt, say)
                # go: the finally below still gives the waiter an outcome.
                if isinstance(caught, Exception):
                    error = caught
                else:
                    error = RuntimeError(f"{type(caught).__name__}: {caught}")
                    raise
            finally:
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

        winner: Outcome | None = None
        outcomes: list[Outcome] = []
        began = time.monotonic()
        deadline = None if plan_timeout is None else began + plan_timeout
        try:
            while winner is None and len(outcomes) < len(threads):
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    break
                try:
                    outcome = answers.get(timeout=min(0.1, remaining) if remaining else 0.1)
                except queue.Empty:
                    continue
                if outcome.ok:
                    winner = outcome
                else:
                    outcomes.append(outcome)
        finally:
            # Stop the branches that lost, then wait for their threads before
            # the machines are removed - even if the loop above raised.
            stopping.set()
            with lock:
                for process in running.values():
                    process.cancel()  # type: ignore[attr-defined]
            # Only a short grace is needed once the winner is chosen: commands
            # were cancelled above and callables are cooperative. Do not hold
            # branch teardown for the full plan_timeout.
            join_deadline = time.monotonic() + 0.5
            for thread in threads:
                thread.join(timeout=max(0.0, join_deadline - time.monotonic()))
        answer: Outcome | None = winner
        if answer is None:
            succeeded = [each for each in outcomes if each.ok]
            pool = succeeded or outcomes
            answer = min(pool, key=lambda each: each.seconds) if pool else None
        if keep_winner and answer is not None and answer.ok:
            answer = replace(answer, points=_points(made))
            keep.add(answer.branch.id)
    if keep_winner:
        for get, resource in _cleanup_checks(client, made, keep):
            with _expect_removed(resource):
                get(resource)
    return answer


async def _verify_async(branch: models.Machine, result, verify) -> None:
    if verify is None:
        return
    if hasattr(result, "ok") and not result.ok:
        raise RuntimeError("the plan's command failed")
    verified = verify(branch)
    if inspect.isawaitable(verified):
        verified = await verified
    if not verified:
        raise RuntimeError("the branch failed verification")


@asynccontextmanager
async def aexplore(
    client,
    machine: str,
    plans: Mapping[str, Plan],
    *,
    name: str | None = None,
    timeout: float | None = None,
    plan_timeout: float | None = 600.0,
    verify=None,
) -> AsyncIterator[Exploration]:
    """The async form of :func:`explore` (a plan may be a coroutine function)."""
    if not plans:
        raise ValueError("give at least one plan")
    async with client.machine.branches(
        machine, count=len(plans), name=name, timeout=timeout
    ) as made:
        run = Exploration(branches=list(made))

        async def attempt(label: str, plan: Plan, branch: models.Machine) -> Outcome:
            began = time.monotonic()
            result: models.ExecResult | None = None
            error: Exception | None = None
            try:
                if callable(plan):
                    result = await _run_async(plan, branch, verify)
                else:
                    result = await client.machine.exec(
                        branch.id, plan, timeout=_command_timeout(timeout, plan_timeout)
                    )
                    await _verify_async(branch, result, verify)
            except Exception as caught:
                error = caught
            return Outcome(
                plan=label,
                branch=branch,
                seconds=time.monotonic() - began,
                result=result,
                error=error,
            )

        pairs = [
            (label, plan, branch)
            for (label, plan), branch in zip(plans.items(), made, strict=True)
        ]
        tasks = [
            asyncio.create_task(attempt(label, plan, branch))
            for label, plan, branch in pairs
        ]
        try:
            results = await asyncio.wait_for(
                asyncio.gather(*tasks, return_exceptions=True),
                timeout=plan_timeout,
            )
        except asyncio.TimeoutError:
            def outcome_of(task):
                if task.cancelled():
                    return RuntimeError("the plan was cancelled")
                if task.done() and task.exception() is not None:
                    return task.exception()
                return RuntimeError("the plan did not finish before the deadline")

            results = [outcome_of(task) for task in tasks]
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        outcomes = []
        for (label, _, branch), result in zip(pairs, results, strict=True):
            if isinstance(result, BaseException):
                error = (
                    result
                    if isinstance(result, Exception)
                    else RuntimeError(f"{type(result).__name__}: {result}")
                )
                outcomes.append(
                    Outcome(plan=label, branch=branch, seconds=0.0, error=error)
                )
            else:
                outcomes.append(result)
        run.outcomes = outcomes
        yield run


async def arace(
    client,
    machine: str,
    plans: Mapping[str, Plan],
    *,
    name: str | None = None,
    timeout: float | None = None,
    keep_winner: bool = False,
    plan_timeout: float | None = 600.0,
    verify=None,
) -> Outcome | None:
    """The async form of :func:`race`: every plan at once, the fastest success.

    As in :func:`race`, every branch is removed before it returns unless
    ``keep_winner`` is true: then the caller owns the winning machine and its
    source point ids (``winner.points``) and must remove both.
    If all plans fail, the fastest failure is returned without retaining resources.
    """
    if not plans:
        raise ValueError("give at least one plan")
    keep: set[str] = set()
    async with client.machine.branches(
        machine, count=len(plans), name=name, timeout=timeout, keep=keep
    ) as made:

        running: dict[str, object] = {}
        stopping = False

        async def attempt(label: str, plan: Plan, branch: models.Machine) -> Outcome:
            began = time.monotonic()
            result: models.ExecResult | None = None
            error: Exception | None = None
            try:
                if callable(plan):
                    result = await _run_async(plan, branch, verify)
                else:
                    process = await client.machine.spawn(
                        branch.id,
                        plan,
                        timeout=_command_timeout(timeout, plan_timeout),
                    )
                    running[branch.id] = process
                    if stopping:
                        process.cancel()
                    await process.end()
                    output, errors = bytearray(), bytearray()
                    code: int | None = None
                    signal: str | None = None
                    while True:
                        written = await process.read()
                        if written is None:
                            break
                        which = written.WhichOneof("written")
                        if which == "output":
                            output += written.output
                        elif which == "errors":
                            errors += written.errors
                        elif which == "exited":
                            if written.exited.WhichOneof("exited") == "code":
                                code = written.exited.code
                            else:
                                signal = written.exited.signal
                    result = models.ExecResult(bytes(output), bytes(errors), code, signal)
                    await _verify_async(branch, result, verify)
            except Exception as caught:
                error = caught
            return Outcome(
                plan=label,
                branch=branch,
                seconds=time.monotonic() - began,
                result=result,
                error=error,
            )

        tasks = {
            asyncio.create_task(attempt(label, plan, branch))
            for (label, plan), branch in zip(plans.items(), made, strict=True)
        }
        winner: Outcome | None = None
        finished: list[Outcome] = []
        deadline = time.monotonic() + (plan_timeout if plan_timeout is not None else 600.0)
        try:
            while tasks and winner is None:
                left = deadline - time.monotonic()
                if left <= 0:
                    break
                done, tasks = await asyncio.wait(
                    tasks, timeout=left, return_when=asyncio.FIRST_COMPLETED
                )
                for task in done:
                    if task.cancelled():
                        continue
                    outcome = task.result()
                    if outcome.ok:
                        # Several may finish in one batch: keep the fastest.
                        if winner is None or outcome.seconds < winner.seconds:
                            winner = outcome
                    else:
                        finished.append(outcome)
        finally:
            stopping = True
            for process in running.values():
                process.cancel()  # type: ignore[attr-defined]
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        answer: Outcome | None = winner
        if answer is None:
            # `finished` only holds failures (successes set `winner` directly).
            # Match sync `race`: with no success, report the fastest failure.
            answer = min(finished, key=lambda each: each.seconds) if finished else None
        if keep_winner and answer is not None and answer.ok:
            answer = replace(answer, points=_points(made))
            keep.add(answer.branch.id)
    if keep_winner:
        for get, resource in _cleanup_checks(client, made, keep):
            with _expect_removed(resource):
                await get(resource)
    return answer


def _cleanup_checks(client: Any, made: Any, keep: set[str]) -> Iterator[tuple[Callable, str]]:
    # Native branches() suppresses teardown errors. Check only this race's IDs;
    # the official SDK adapter lacks point.get and native MissingError semantics.
    if not hasattr(client.point, "get"):
        return
    for branch in made:
        if branch.id not in keep:
            yield client.machine.get, branch.id
    if not keep:
        for point in _points(made):
            yield client.point.get, point


@contextmanager
def _expect_removed(resource: str) -> Iterator[None]:
    try:
        yield
    except MissingError:
        return
    except VirtaxError as error:
        message = f"Could not verify race cleanup for {resource}: {error}"
    else:
        message = f"Race cleanup left {resource} behind"
    warnings.warn(message, RuntimeWarning, stacklevel=3)


def _points(made: Any) -> tuple[str, ...]:
    """Source point ids attached to a `branches()` yield."""
    return tuple(getattr(made, "points", ()))
