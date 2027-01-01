"""Round-five ownership/deadline counterexamples on the loopback fake plane."""

import asyncio
import threading
import time

import pytest

from virtax_flow import acanary, canary
from virtax_flow.errors import Failure, VirtaxError


@pytest.mark.parametrize("cleanup_fails", [False, True])
async def test_fork_setup_repeated_cancel_joins_cleanup(aclient, monkeypatch, cleanup_fails):
    source = await aclient.machine.create((await aclient.image.oci("alpine")).id, wait=True)
    before = {d.id for d in await aclient.disk.list()}
    entered, cleaning, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
    until, stop = aclient.machine.until, aclient.machine.stop

    async def blocked_until(mid, phase, **kw):
        if mid != source.id and phase == "running":
            entered.set()
            await asyncio.Event().wait()
        return await until(mid, phase, **kw)

    async def blocked_stop(mid, **kw):
        cleaning.set()
        await release.wait()
        return await stop(mid, **kw)

    monkeypatch.setattr(aclient.machine, "until", blocked_until)
    monkeypatch.setattr(aclient.machine, "stop", blocked_stop)
    if cleanup_fails:
        async def fail_remove(*args, **kwargs):
            raise VirtaxError(Failure("unavailable", "unavailable", "removal unavailable"))

        monkeypatch.setattr(aclient.machine, "remove", fail_remove)
    task = asyncio.create_task(aclient.machine.fork_many(source.id, count=1))
    await asyncio.wait_for(entered.wait(), 3)
    task.cancel()
    await asyncio.wait_for(cleaning.wait(), 3)
    task.cancel()
    await asyncio.sleep(0)
    pending = not task.done()
    release.set()
    with pytest.raises(asyncio.CancelledError) as caught:
        await asyncio.wait_for(task, 3)
    assert pending, "setup teardown must retain ownership through repeated cancellation"
    if cleanup_fails:
        # Older asyncio Tasks replace a propagated CancelledError, retaining
        # the original in __context__ rather than copying its explicit cause.
        # Verify the public exception chain, not a version-specific Task wrapper.
        # Do not inspect task.exception()/result() first: cancellation exception
        # retrieval itself consumes the original exception on older runtimes.
        cause = caught.value
        seen = set()
        while cause is not None and not isinstance(cause, VirtaxError):
            assert id(cause) not in seen, "cyclic cancellation exception chain"
            seen.add(id(cause))
            cause = cause.__cause__ or cause.__context__
        assert isinstance(cause, VirtaxError) and cause.code == "cleanup-incomplete"
        machines = {m.id for m in await aclient.machine.list()}
        points = {p.id for p in await aclient.point.list()}
        disks = {d.id for d in await aclient.disk.list()}
        assert set(cause.failure.fields["machines"]) == machines - {source.id}
        assert set(cause.failure.fields["points"]) == points
        assert set(cause.failure.fields["disks"]) == disks - before
        assert len(machines) == 2 and len(points) == 1 and len(disks - before) == 1
        return
    assert [m.id for m in await aclient.machine.list()] == [source.id]
    assert not await aclient.point.list()
    assert {d.id for d in await aclient.disk.list()} == before


def test_sync_rollback_retries_point_cleanup(client, machine, monkeypatch):
    port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 8080))
    promotion = canary(client, machine.id, {"a": ["hostname"]}, port=port.id, probe=lambda _: True)
    extra = client.machine.capture(machine.id, wait=True)
    promotion.points += (extra.id,)
    remove = client.point.remove

    def fail(pid, **kwargs):
        if pid == extra.id:
            raise VirtaxError(Failure("unavailable", "unavailable", "transient point outage"))
        return remove(pid, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(client.point, "remove", fail)
        with pytest.raises(VirtaxError, match="cleanup-incomplete"):
            promotion.rollback()
    assert [p.id for p in client.point.list()] == [extra.id]
    promotion.rollback()
    promotion.rollback()
    assert promotion._rolled_back
    assert [m.id for m in client.machine.list()] == [machine.id]
    assert not client.point.list()
    assert len(client.disk.list()) == 1
    assert client.port.get(port.id).to == machine.id


async def test_async_rollback_retries_point_cleanup(aclient, monkeypatch):
    net = await aclient.network.create()
    machine = await aclient.machine.create(
        (await aclient.image.oci("alpine")).id,
        devices=[aclient.machine.device.net("eth0", net.id)], wait=True,
    )
    port = await aclient.port.allocate("public", "tcp", to=(machine.id, "eth0", 8080))
    promotion = await acanary(
        aclient, machine.id, {"a": ["hostname"]}, port=port.id, probe=lambda _: True,
    )
    extra = await aclient.machine.capture(machine.id, wait=True)
    promotion.points += (extra.id,)
    remove = aclient.point.remove

    async def fail(pid, **kwargs):
        if pid == extra.id:
            raise VirtaxError(Failure("unavailable", "unavailable", "transient point outage"))
        return await remove(pid, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(aclient.point, "remove", fail)
        with pytest.raises(VirtaxError, match="cleanup-incomplete"):
            await promotion.arollback()
    assert [p.id for p in await aclient.point.list()] == [extra.id]
    await promotion.arollback()
    await promotion.arollback()
    assert promotion._rolled_back
    assert [m.id for m in await aclient.machine.list()] == [machine.id]
    assert not await aclient.point.list()
    assert len(await aclient.disk.list()) == 1
    assert (await aclient.port.get(port.id)).to == machine.id


@pytest.mark.parametrize("custom", [False, True])
def test_exec_timeout_includes_open_stdin(client, machine, cluster, custom):
    if custom:
        cluster._exec_handler = lambda *_: {"output": b"should not run"}
    proc = client.machine.spawn(machine.id, ["hostname"], timeout=1)
    done = threading.Event()
    result = []

    def read():
        try:
            result.extend(proc.read())
        except Exception as error:
            result.append(error)
        finally:
            done.set()

    thread = threading.Thread(target=read, daemon=True)
    thread.start()
    try:
        expired = done.wait(1.6)
    finally:
        proc.end()
        thread.join(3)
    assert expired, "command deadline must expire without stdin EOF"
    assert len(result) == 1 and isinstance(result[0], VirtaxError)
    assert result[0].code == "timed-out"


def test_sync_canary_loser_lost_stop_reply_cleans_unreturned_winner(client, machine, monkeypatch):
    port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 8080))
    before = {d.id for d in client.disk.list()}
    stop = client.machine.stop

    def lost_reply(mid, **kwargs):
        stop(mid, **kwargs)
        raise VirtaxError(Failure("unavailable", "unavailable", "lost stop reply"))

    monkeypatch.setattr(client.machine, "stop", lost_reply)
    with pytest.raises(VirtaxError, match="cleanup-incomplete"):
        canary(client, machine.id, {"a": ["hostname"], "b": ["hostname"]},
               port=port.id, probe=lambda _: True)
    assert [m.id for m in client.machine.list()] == [machine.id]
    assert not client.point.list()
    assert {d.id for d in client.disk.list()} == before
    assert client.port.get(port.id).to == machine.id


def test_exec_handler_uses_only_remaining_deadline(client, machine, cluster):
    def handler(*_):
        time.sleep(0.65)
        return {"output": b"late"}

    cluster._exec_handler = handler
    proc = client.machine.spawn(machine.id, ["hostname"], timeout=1)
    time.sleep(0.65)
    proc.end()
    with pytest.raises(VirtaxError, match="timed-out"):
        list(proc.read())
