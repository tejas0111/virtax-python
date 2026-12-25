"""A deadline only invalidates plans still running when it expires."""

import asyncio
import time

import pytest

from virtax_flow import ExecResult, aexplore, explore


def inventory(cluster):
    return set(cluster._machines), set(cluster._points), set(cluster._disks)


def success(branch):
    return ExecResult(b"ok", b"", 0)


@pytest.mark.parametrize("asynchronous", [False, True], ids=["explore", "aexplore"])
@pytest.mark.parametrize("labels", [("a", "b"), ("b", "a"), ("b", "c")])
async def test_only_unfinished_plans_time_out(
    client, aclient, machine, cluster, asynchronous, labels
):
    before = inventory(cluster)
    cancelled = set()

    def slow(branch):
        time.sleep(0.2)
        return success(branch)

    async def aslow(branch):
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelled.add(branch.id)
            # Suppressing cancellation must not turn a timeout into a win.
            return success(branch)

    delayed = aslow if asynchronous else slow
    plans = {label: success if label == "a" else delayed for label in labels}
    if asynchronous:
        async with aexplore(aclient, machine.id, plans, plan_timeout=0.1) as run:
            assert cancelled == {run.of(label).branch.id for label in labels if label != "a"}
    else:
        with explore(client, machine.id, plans, plan_timeout=0.1) as run:
            pass

    assert inventory(cluster) == before
    assert [outcome.plan for outcome in run.outcomes] == list(labels)
    if "a" in labels:
        assert run.of("a").ok and run.of("a").text == "ok"
        assert run.winner is run.of("a")
    else:
        assert run.winner is None
    for outcome in run.outcomes:
        if outcome.plan != "a":
            assert not outcome.ok and isinstance(outcome.error, TimeoutError)


def test_late_verification_cannot_win_during_cleanup(client, machine, cluster):
    before = inventory(cluster)

    def verify(branch):
        time.sleep(0.2)
        return True

    with explore(client, machine.id, {"late": success}, verify=verify, plan_timeout=0.1) as run:
        assert run.winner is None
        assert isinstance(run.of("late").error, TimeoutError)
    assert inventory(cluster) == before
