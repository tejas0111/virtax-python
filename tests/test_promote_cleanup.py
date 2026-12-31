"""Promotion teardown with asynchronous control-plane shutdown and cancellation."""

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from virtax_flow.errors import VirtaxError
from virtax_flow.promote import Promotion, acanary


@pytest.mark.parametrize("action", ["commit", "rollback"])
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("shutdown_fails", [False, True])
async def test_promotion_waits_for_shutdown_before_releasing_resources(
    action,
    asynchronous,
    shutdown_fails,
):
    stopped = set()
    events = []
    retired = "mch_old" if action == "commit" else "mch_new"
    route = SimpleNamespace(id="prt_test", to="mch_new", net="eth0", inside=80)

    def until(mid, phase, **kwargs):
        assert phase == "stopped"
        if shutdown_fails:
            raise TimeoutError("shutdown not confirmed")
        stopped.add(mid)
        events.append("stopped")

    def remove(*args, **kwargs):
        assert retired in stopped, "resources released before shutdown completed"
        events.append("removed")

    wrap = AsyncMock if asynchronous else Mock
    client = SimpleNamespace(
        machine=SimpleNamespace(
            stop=wrap(), until=wrap(side_effect=until), remove=wrap(side_effect=remove)
        ),
        point=SimpleNamespace(remove=wrap(side_effect=remove)),
        port=SimpleNamespace(
            get=wrap(return_value=route),
            point=wrap(
                return_value=SimpleNamespace(id="prt_test", to="mch_old", net="eth0", inside=80)
            ),
        ),
    )
    promotion = Promotion(
        client,
        SimpleNamespace(id="mch_old"),
        SimpleNamespace(id="mch_new"),
        "prt_test",
        "eth0",
        80,
        "https://test",
        ("mch_old", "eth0", 80),
        points=("pnt_test",),
    )

    async def finalize():
        if asynchronous:
            await getattr(promotion, "a" + action)()
        else:
            getattr(promotion, action)()

    if shutdown_fails:
        with pytest.raises(VirtaxError, match="shutdown not confirmed"):
            await finalize()
        assert not promotion.committed
        assert events == []
        return
    await finalize()
    assert events == ["stopped", "removed", "removed"]


async def test_cancelled_canary_joins_plans_before_branch_cleanup():
    entered = asyncio.Event()
    plan_finished = asyncio.Event()
    cleanup_observations = []
    plans = []

    async def execute(*args, **kwargs):
        plans.append(asyncio.current_task())
        entered.set()
        try:
            await asyncio.Event().wait()
        finally:
            plan_finished.set()

    @asynccontextmanager
    async def branches(*args, **kwargs):
        try:
            yield [SimpleNamespace(id="mch_branch")]
        finally:
            cleanup_observations.append(plan_finished.is_set())

    client = SimpleNamespace(
        machine=SimpleNamespace(
            get=AsyncMock(return_value=SimpleNamespace(id="mch_old")),
            branches=branches,
            exec=execute,
        )
    )
    task = asyncio.create_task(
        acanary(
            client,
            "mch_old",
            {"plan": ["migrate"]},
            port="prt_test",
            probe=lambda _: True,
        )
    )
    await entered.wait()
    try:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert cleanup_observations == [True], "branch cleanup raced a live plan"
    finally:
        for plan in plans:
            plan.cancel()
        await asyncio.gather(*plans, return_exceptions=True)
