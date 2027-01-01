"""Deterministic ownership and interruption regressions for promotion rollback."""

import asyncio

import pytest

from virtax_flow import acanary, canary
from virtax_flow.errors import VirtaxError


class Abort(BaseException):
    pass


async def seed(client):
    net = await client.network.create()
    disk = await client.image.oci("alpine")
    machine = await client.machine.create(
        disk.id, devices=[client.machine.device.net("eth0", net.id)], wait=True,
    )
    port = await client.port.allocate("public", "tcp", to=(machine.id, "eth0", 8080))
    return machine, port


@pytest.mark.parametrize("mode", ["routing", "rollback", "context-exit"])
async def test_cancellation_joins_route_restore_and_cleanup(aclient, monkeypatch, mode):
    machine, port = await seed(aclient)
    during_routing = mode == "routing"
    entered, release = asyncio.Event(), asyncio.Event()
    point = aclient.port.point

    async def blocked(pid, *, to):
        if (to[0] != machine.id) == during_routing:
            entered.set()
            await release.wait()
        return await point(pid, to=to)

    if not during_routing:
        promotion = await acanary(
            aclient, machine.id, {"a": ["hostname"]}, port=port.id, probe=lambda _: True,
        )

    async def rollback():
        if mode == "context-exit":
            async with promotion:
                pass
        else:
            await promotion.arollback()

    monkeypatch.setattr(aclient.port, "point", blocked)
    task = asyncio.create_task(
        acanary(aclient, machine.id, {"a": ["hostname"]}, port=port.id, probe=lambda _: True)
        if during_routing else rollback()
    )
    await asyncio.wait_for(entered.wait(), 3)
    task.cancel()
    await asyncio.sleep(0)
    if not during_routing:
        assert not task.done(), "rollback must join the in-flight restore"
        task.cancel()  # repeated parent cancellation must not cancel owned teardown
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 3)
    assert (await aclient.port.get(port.id)).to == machine.id
    assert len(await aclient.machine.list()) == 1
    assert not await aclient.point.list(of=machine.id)
    if not during_routing:
        await promotion.arollback()  # completed rollback is idempotent


@pytest.mark.parametrize("async_probe", [False, True])
async def test_async_probe_baseexception_restores_resources(aclient, async_probe):
    machine, port = await seed(aclient)

    def probe(_):
        raise Abort("probe aborted")

    async def aprobe(_):
        await asyncio.sleep(0)
        raise Abort("probe aborted")

    with pytest.raises(Abort, match="probe aborted"):
        await acanary(
            aclient, machine.id, {"a": ["hostname"]}, port=port.id,
            probe=aprobe if async_probe else probe,
        )
    assert (await aclient.port.get(port.id)).to == machine.id
    assert len(await aclient.machine.list()) == 1
    assert not await aclient.point.list(of=machine.id)


async def test_async_failed_route_restore_is_retryable(aclient, monkeypatch):
    machine, port = await seed(aclient)
    promotion = await acanary(
        aclient, machine.id, {"a": ["hostname"]}, port=port.id, probe=lambda _: True,
    )

    async def fail(*args, **kwargs):
        raise RuntimeError("route unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(aclient.port, "point", fail)
        with pytest.raises(VirtaxError, match="route unavailable"):
            await promotion.arollback()
    assert not promotion._finalizing
    await promotion.arollback()
    assert (await aclient.port.get(port.id)).to == machine.id
    assert len(await aclient.machine.list()) == 1


def test_sync_rollback_preserves_operator_route_and_resources(client, machine):
    port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 8080))
    promotion = canary(
        client, machine.id, {"a": ["hostname"]}, port=port.id, probe=lambda _: True,
    )
    operator = (machine.id, "eth0", 9090)
    client.port.point(port.id, to=operator)
    with pytest.raises(VirtaxError, match="rollback-incomplete"):
        promotion.rollback()
    route = client.port.get(port.id)
    assert (route.to, route.net, route.inside) == operator
    assert len(client.machine.list()) == 2 and client.point.list(of=machine.id)
    client.port.point(port.id, to=promotion.candidate_target)
    promotion.rollback()
    assert len(client.machine.list()) == 1


async def test_async_rollback_preserves_operator_route_and_resources(aclient):
    machine, port = await seed(aclient)
    promotion = await acanary(
        aclient, machine.id, {"a": ["hostname"]}, port=port.id, probe=lambda _: True,
    )
    operator = (machine.id, "eth0", 9090)
    await aclient.port.point(port.id, to=operator)
    with pytest.raises(VirtaxError, match="rollback-incomplete"):
        await promotion.arollback()
    route = await aclient.port.get(port.id)
    assert (route.to, route.net, route.inside) == operator
    assert len(await aclient.machine.list()) == 2
    assert await aclient.point.list(of=machine.id)
    await aclient.port.point(port.id, to=promotion.candidate_target)
    await promotion.arollback()
    assert len(await aclient.machine.list()) == 1
