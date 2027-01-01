"""Real loopback gRPC regressions; no live virtax cluster is used."""

import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import grpc
import pytest

from virtax_flow import AsyncClient, Client, _common
from virtax_flow._pb.virtax.control import cluster_pb2, cluster_pb2_grpc
from virtax_flow.aio import _started
from virtax_flow.errors import Failure, VirtaxError


@pytest.fixture(params=[False, True], ids=["initial-headers", "reconnect-headers"])
def stalled_events(request, monkeypatch):
    monkeypatch.setattr(_common, "REOPEN_PAUSE", 0.01)
    entered = threading.Event()
    ended = threading.Event()

    class Stalled(cluster_pb2_grpc.ClusterServicer):
        calls = 0

        def Events(self, request_, context):
            self.calls += 1
            if request.param and self.calls == 1:
                context.send_initial_metadata(())
                return
            entered.set()
            context.add_callback(ended.set)
            while context.is_active():
                time.sleep(0.005)
            return
            yield  # Make this a server-stream handler without any messages.

    server = grpc.server(ThreadPoolExecutor(max_workers=4))
    cluster_pb2_grpc.add_ClusterServicer_to_server(Stalled(), server)
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    try:
        yield f"127.0.0.1:{port}", entered, ended, request.param
    finally:
        server.stop(0).wait()


def test_sync_until_deadline_includes_headers(stalled_events, monkeypatch):
    endpoint, entered, ended, reconnect = stalled_events
    with Client(endpoint, "test") as client:
        monkeypatch.setattr(client.machine, "_get", lambda *a, **kw: SimpleNamespace(
            phase="stopped", called_off=None,
        ))
        calls = [client._cluster.Events(
            cluster_pb2.EventsRequest(follow=True), timeout=5 if reconnect else None,
        )]
        try:
            if reconnect:
                calls[0].initial_metadata()
                calls.append(client._cluster.Events(cluster_pb2.EventsRequest(follow=True)))
            # Exclude channel/thread startup from the short deadline. The real
            # stalled RPCs have no transport deadline: until must bound header waiting
            # itself, on both the first subscription and a reopened stream.
            assert entered.wait(5), "stalled Events handler did not start"
            prepared = iter(calls)
            monkeypatch.setattr(client, "_open", lambda *a, **kw: next(prepared))
            start = time.monotonic()
            with pytest.raises(VirtaxError) as caught:
                client.machine.until("mch_test", "running", timeout=0.03)
            elapsed = time.monotonic() - start
            assert caught.value.code == "timed-out"
            # Allow scheduling jitter, but reject immediate failure or the
            # default ten-second header wait instead of the caller's deadline.
            assert 0.015 <= elapsed < 1.0
            assert ended.wait(2)  # Still inside the open client context.
        finally:
            for call in calls:
                call.cancel()  # Also release the handler if any assertion fails.


async def test_async_until_deadline_includes_headers(stalled_events, monkeypatch):
    endpoint, entered, ended, reconnect = stalled_events
    async with AsyncClient(endpoint, "test") as client:
        async def get(*args, **kwargs):
            return SimpleNamespace(phase="stopped", called_off=None)

        monkeypatch.setattr(client.machine, "_get", get)
        calls = [client._cluster.Events(
            cluster_pb2.EventsRequest(follow=True), timeout=5 if reconnect else None,
        )]
        try:
            if reconnect:
                await asyncio.wait_for(calls[0].initial_metadata(), 5)
                calls.append(client._cluster.Events(cluster_pb2.EventsRequest(follow=True)))
            assert await asyncio.to_thread(entered.wait, 5), "stalled Events handler did not start"
            prepared = iter(calls)

            async def opened(*args, **kwargs):
                return next(prepared)

            monkeypatch.setattr(client, "_open", opened)
            start = time.monotonic()
            with pytest.raises(VirtaxError) as caught:
                await client.machine.until("mch_test", "running", timeout=0.03)
            elapsed = time.monotonic() - start
            assert caught.value.code == "timed-out"
            assert 0.015 <= elapsed < 1.0
            assert await asyncio.to_thread(ended.wait, 2)
        finally:
            for call in calls:
                call.cancel()


async def test_async_cancel_before_headers_cancels_rpc(stalled_events, monkeypatch):
    endpoint, entered, ended, _ = stalled_events
    async with AsyncClient(endpoint, "test") as client:
        async def get(*args, **kwargs):
            return SimpleNamespace(phase="stopped", called_off=None)

        monkeypatch.setattr(client.machine, "get", get)
        task = asyncio.create_task(client.machine.until("mch_test", "running"))
        assert await asyncio.to_thread(entered.wait, 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert await asyncio.to_thread(ended.wait, 0.5)


class StartupRpcError(grpc.RpcError):
    def code(self):
        return grpc.StatusCode.UNAVAILABLE

    def details(self):
        return "startup unavailable"


@pytest.mark.parametrize("error", [RuntimeError("startup"), StartupRpcError()])
async def test_async_started_cancels_on_startup_errors(error):
    class Call:
        cancelled = False

        async def initial_metadata(self):
            raise error

        def cancel(self):
            self.cancelled = True

    call = Call()
    with pytest.raises((RuntimeError, VirtaxError)):
        await _started(call)
    assert call.cancelled


async def test_async_branch_teardown_joins_repeated_cancellation(aclient, monkeypatch):
    disk = await aclient.image.oci("busybox")
    seed = await aclient.machine.create(disk.id, wait=True)
    entered, release = asyncio.Event(), asyncio.Event()
    stop = aclient.machine.stop

    async def blocked(machine, **kwargs):
        entered.set()
        await release.wait()
        return await stop(machine, **kwargs)

    monkeypatch.setattr(aclient.machine, "stop", blocked)

    async def work():
        async with aclient.machine.branches(seed.id, count=2):
            pass

    task = asyncio.create_task(work())
    await asyncio.wait_for(entered.wait(), 2)
    for _ in range(3):
        task.cancel()
        await asyncio.sleep(0)
        assert not task.done()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 2)
    assert [m.id for m in await aclient.machine.list()] == [seed.id]
    assert await aclient.point.list() == []
    assert len(await aclient.disk.list()) == 1


def test_sync_branch_cleanup_success_and_already_absent(client):
    seed = client.machine.create(client.image.oci("busybox").id, wait=True)
    with client.machine.branches(seed.id, count=2) as branches:
        client.machine.stop(branches[0].id)
        client.machine.until(branches[0].id, "stopped", timeout=1)
        client.machine.remove(branches[0].id, disks="all")
    assert [m.id for m in client.machine.list()] == [seed.id]
    assert client.point.list() == []
    assert len(client.disk.list()) == 1


async def test_async_branch_cleanup_success_and_already_absent(aclient):
    seed = await aclient.machine.create((await aclient.image.oci("busybox")).id, wait=True)
    async with aclient.machine.branches(seed.id, count=2) as branches:
        await aclient.machine.stop(branches[0].id)
        await aclient.machine.until(branches[0].id, "stopped", timeout=1)
        await aclient.machine.remove(branches[0].id, disks="all")
    assert [m.id for m in await aclient.machine.list()] == [seed.id]
    assert await aclient.point.list() == []
    assert len(await aclient.disk.list()) == 1


def test_sync_branch_point_cleanup_failure_is_reported(client, monkeypatch):
    seed = client.machine.create(client.image.oci("busybox").id, wait=True)

    def unavailable(*args, **kwargs):
        raise VirtaxError(Failure("unavailable", "unavailable", "point outage"))

    with (
        pytest.raises(VirtaxError, match="cleanup-incomplete") as caught,
        client.machine.branches(seed.id, count=1) as branches,
    ):
        monkeypatch.setattr(client.point, "remove", unavailable)
    assert caught.value.failure.fields["points"] == branches.points
    assert [m.id for m in client.machine.list()] == [seed.id]


@pytest.mark.parametrize("cancellations", [1, 3])
async def test_async_cancelled_cleanup_failure_preserves_cancellation(
    aclient, monkeypatch, cancellations,
):
    seed = await aclient.machine.create((await aclient.image.oci("busybox")).id, wait=True)
    entered, release = asyncio.Event(), asyncio.Event()
    observed: list[asyncio.CancelledError] = []
    owned_points: list[str] = []

    async def unavailable(*args, **kwargs):
        entered.set()
        await release.wait()
        raise VirtaxError(Failure("unavailable", "unavailable", "remove outage"))

    async def work():
        try:
            async with aclient.machine.branches(seed.id, count=1) as branches:
                owned_points.extend(branches.points)
                monkeypatch.setattr(aclient.machine, "remove", unavailable)
        except asyncio.CancelledError as error:
            # Python 3.10 Tasks replace CancelledError at the task boundary,
            # dropping its cause (even with direct await rather than wait_for).
            # Inspect the context manager's error before that boundary, while
            # separately checking that cancellation reaches the caller below.
            observed.append(error)
            raise

    task = asyncio.create_task(work())
    await asyncio.wait_for(entered.wait(), 2)
    for _ in range(cancellations):
        task.cancel()
        await asyncio.sleep(0)
        assert not task.done()  # Shielded cleanup still owns the resources.
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 2)
    assert task.cancelled()
    assert len(observed) == 1
    failure = observed[0].__cause__
    assert isinstance(failure, VirtaxError)
    assert failure.code == "cleanup-incomplete"
    assert failure.failure.fields["points"] == owned_points
    assert "remove outage" in str(failure)
    assert [point.id for point in await aclient.point.list()] == owned_points


@pytest.mark.parametrize("action", ["stop", "until", "remove"])
@pytest.mark.parametrize("body_fails", [False, True])
def test_sync_branches_cleanup_failure_is_not_silent(client, monkeypatch, action, body_fails):
    seed = client.machine.create(client.image.oci("busybox").id, wait=True)
    body_error = RuntimeError("body failed")
    original = getattr(client.machine, action)

    def unavailable(*args, **kwargs):
        if action == "stop":
            original(*args, **kwargs)  # Lost reply after the stop was accepted.
        raise VirtaxError(Failure("unavailable", "unavailable", "injected removal outage"))

    with (
        pytest.raises(RuntimeError if body_fails else VirtaxError) as caught,
        client.machine.branches(seed.id, count=2) as branches,
    ):
        monkeypatch.setattr(client.machine, action, unavailable)
        if body_fails:
            raise body_error
    failure = caught.value.__cause__ if body_fails else caught.value
    assert isinstance(failure, VirtaxError)
    assert failure.code == "cleanup-incomplete"
    assert failure.failure.fields["machines"] == [m.id for m in branches]
    assert failure.failure.fields["points"] == branches.points
    if body_fails:
        assert caught.value is body_error
    if action == "remove":
        assert {m.id for m in client.machine.list()} == {seed.id, *(m.id for m in branches)}
        assert {p.id for p in client.point.list()} == set(branches.points)


@pytest.mark.parametrize("action", ["stop", "until", "remove"])
@pytest.mark.parametrize("body_fails", [False, True])
async def test_async_branches_cleanup_failure_is_not_silent(
    aclient, monkeypatch, action, body_fails,
):
    seed = await aclient.machine.create((await aclient.image.oci("busybox")).id, wait=True)
    body_error = RuntimeError("body failed")
    original = getattr(aclient.machine, action)

    async def unavailable(*args, **kwargs):
        if action == "stop":
            await original(*args, **kwargs)
        raise VirtaxError(Failure("unavailable", "unavailable", "injected removal outage"))

    with pytest.raises(RuntimeError if body_fails else VirtaxError) as caught:
        async with aclient.machine.branches(seed.id, count=2) as branches:
            monkeypatch.setattr(aclient.machine, action, unavailable)
            if body_fails:
                raise body_error
    failure = caught.value.__cause__ if body_fails else caught.value
    assert isinstance(failure, VirtaxError)
    assert failure.code == "cleanup-incomplete"
    assert failure.failure.fields["machines"] == [m.id for m in branches]
    assert failure.failure.fields["points"] == branches.points
    if body_fails:
        assert caught.value is body_error
    if action == "remove":
        assert {p.id for p in await aclient.point.list()} == set(branches.points)
