"""Blue-green promotion on virtax's memory forks.

    with virtax.canary(client, production.id, plans, port=port.id,
                       probe=lambda url: checks_pass(url)) as promotion:
        print("serving", promotion.branch.name, "at", promotion.url)
        # leaving the block rolls back if commit() was not called

One running machine is forked into N branches, each plan runs in its own
branch, the fastest success takes the public port, and a probe decides whether
to commit or roll back. A rejected probe restores the old machine before the
branch is removed.
"""

from __future__ import annotations

import queue
import threading
import time
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from . import models
from .errors import Failure, VirtaxError
from .speculate import Outcome, _run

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

    def rollback(self) -> None:
        """Point the port back to production and remove the winning branch."""
        with suppress(VirtaxError):
            self.client.port.point(
                self.port, to=(self.production.id, self.net, self.inside)
            )
        with suppress(VirtaxError):
            self.client.machine.stop(self.branch.id)
        with suppress(VirtaxError):
            self.client.machine.remove(self.branch.id, disks="all")

    def commit(self) -> None:
        """Promote the branch to production by removing the old machine."""
        self.client.machine.stop(self.production.id)
        self.client.machine.remove(self.production.id, disks="all")
        self.committed = True

    def __enter__(self) -> Promotion:
        return self

    def __exit__(self, *exc: object) -> None:
        if not self.committed:
            self.rollback()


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

    def attempt(label: str, plan: list[str], branch: models.Machine) -> None:
        began = time.monotonic()
        result, error = _run(client, branch, plan, timeout)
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
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        outcomes = [answers.get_nowait() for _ in threads]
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
    )
