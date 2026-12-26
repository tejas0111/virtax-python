"""The rest of the surface: access keys, the async host/secret/access groups,
async spawn and branches."""

import asyncio

import pytest

import virtax_flow


def test_access_keys(client):
    me = client.access.me()
    assert me.person.email == "ada@example.com"
    assert me.person.name == "Ada"

    made = client.access.create_key("ci")
    assert made.key.id.startswith("key_")
    assert made.secret.startswith("vx_")
    assert [each.id for each in client.access.list_keys().keys] == [made.key.id]
    assert client.access.get_key(made.key.id).name == "ci"
    assert client.access.update_key(made.key.id, name="renamed").name == "renamed"

    assert client.access.provider().issuer
    attempt = client.access.begin()
    assert client.access.finish(attempt.attempt, "yes").token
    pair = client.access.pair("cli")
    assert client.access.pairing(pair.code).what == "cli"
    assert client.access.approve(pair.code).approved == pair.code
    assert client.access.paired(pair.pairing).token
    assert client.access.sign_out().signed_out

    client.access.revoke_key(made.key.id)
    assert list(client.access.list_keys().keys) == []


async def test_async_host_secret_access(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)

    host = await aclient.host.create("app.example.com", to=(machine.id, 80), name="app")
    assert (await aclient.host.get(host.id)).hostname == "app.example.com"
    assert [each.id for each in await aclient.host.list()] == [host.id]
    assert (await aclient.host.ready(host.id)).ready
    await aclient.host.remove(host.id)

    store = await aclient.secret.create_store(name="api", secrets={"A": "1"})
    await aclient.secret.set(store.id, "B", "2")
    stores = (await aclient.secret.list_stores()).stores
    assert set(stores[0].secrets) == {"A", "B"}
    assert aclient.secret.ref(store.id, "A").name == "A"

    me = await aclient.access.me()
    assert me.person.id
    key = await aclient.access.create_key("ci")
    assert (await aclient.access.list_keys()).keys
    assert (await aclient.access.get_key(key.key.id)).name == "ci"
    assert (await aclient.access.update_key(key.key.id, name="renamed")).name == "renamed"
    assert (await aclient.access.provider()).issuer
    await aclient.access.revoke_key(key.key.id)


async def test_async_spawn_and_branches(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)

    process = await aclient.machine.spawn(machine.id, ["echo", "hi"])
    await process.resize(80, 24)
    await process.end()
    result = await process.wait()
    assert result.ok
    assert result.text == "hi\n"

    # Signal a separate long-running process; signalling the echo above could
    # race with its exit and drop the Exited message under CPU load.
    long = await aclient.machine.spawn(machine.id, ["sleep", "30"])
    await long.signal("TERM")
    await long.end()
    await long.wait()

    async with aclient.machine.branches(machine.id, count=2, name="try") as made:
        assert len(made) == 2
        assert {each.id for each in made}.isdisjoint({machine.id})


async def test_async_pins_and_updates(aclient):
    disk = await aclient.disk.create(1024**2, name="d")
    assert (await aclient.disk.pin(disk.id)).id == disk.id
    assert (await aclient.disk.unpin(disk.id)).id == disk.id

    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    point = await aclient.machine.capture(machine.id, wait=True)
    assert (await aclient.point.update(point.id, name="renamed")).name == "renamed"
    assert (await aclient.point.pin(point.id)).id == point.id
    assert (await aclient.point.unpin(point.id)).id == point.id

    network = await aclient.network.create(name="n")
    assert (await aclient.network.update(network.id, name="renamed")).name == "renamed"

    sized = await aclient.machine.resize(machine.id, cpus=2)
    assert sized.cpus == 2
    moved = await aclient.machine.move(machine.id)
    assert moved.on != machine.on
    assert (await aclient.machine.back(machine.id)).on == machine.on
    data = await aclient.disk.create(1024**2)
    assert (
        await aclient.machine.plug(
            machine.id, aclient.machine.device.block("data", data.id)
        )
    ).id == machine.id
    assert (await aclient.machine.unplug(machine.id, "data")).id == machine.id
    assert (
        await aclient.machine.egress(machine.id, "eth0", "deny 0.0.0.0/0 tcp 25")
    ).id == machine.id
    assert (await aclient.machine.names(machine.id, "eth0", ["api"])).id == machine.id


async def test_async_wait_ends_the_command_input_by_itself(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    process = await aclient.machine.spawn(machine.id, ["echo", "hi"])
    result = await process.wait()
    assert result.ok
    assert result.text == "hi\n"


async def test_an_async_process_is_a_context_manager(aclient, monkeypatch):
    from virtax_flow.aio import AsyncProcess

    canceled = []
    real = AsyncProcess.cancel

    def counted(self):
        canceled.append(True)
        real(self)

    monkeypatch.setattr(AsyncProcess, "cancel", counted)
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    async with await aclient.machine.spawn(machine.id, ["echo", "hi"]) as process:
        assert (await process.wait()).ok
    assert canceled


async def test_async_process_cancel_unblocks_its_request_feeder():
    import asyncio

    from virtax_flow.aio import AsyncProcess

    class Call:
        canceled = False

        def cancel(self):
            self.canceled = True

    call = Call()
    outgoing = asyncio.Queue()
    process = AsyncProcess(call, outgoing)
    process.cancel()
    assert call.canceled
    assert outgoing.get_nowait() is None


async def test_an_async_finished_command_stops_its_input_feeder():
    import asyncio

    from virtax_flow._pb.virtax.control import inside_pb2
    from virtax_flow.aio import AsyncProcess

    class Call:
        async def read(self):
            return inside_pb2.Written(exited=inside_pb2.Exited(code=0))

    outgoing: asyncio.Queue = asyncio.Queue()
    process = AsyncProcess(Call(), outgoing)
    assert await process.read() is not None
    assert process._ended
    assert outgoing.get_nowait() is None


async def test_acompare_shows_what_two_async_forks_changed(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    async with aclient.machine.branches(machine.id, count=2) as (left, right):
        await aclient.machine.fs.write(left.id, "/only", "left")
        await aclient.machine.fs.write(right.id, "/only", "right")
        seen = await virtax_flow.acompare(aclient, left.id, right.id)
        assert seen.changed == ("/only",)


async def test_async_direct_send_ignores_refused_send_after_close():
    from virtax_flow._pb.virtax.control import inside_pb2
    from virtax_flow.aio import _can_send_direct, _cygrpc, _send_direct

    if _cygrpc is None:
        pytest.skip("grpcio without cygrpc internals")

    class Cython:
        async def send_serialized_message(self, raw):
            raise _cygrpc.InternalError("send after close")

    class Meta:
        def is_set(self):
            return True

        async def wait(self):
            return True

    class Call:
        _cython_call = Cython()
        _metadata_sent = Meta()
        _done_writing_flag = False

        def done(self):
            return False

        def _request_serializer(self, request):
            return request.SerializeToString()

    call = Call()
    assert _can_send_direct(call)
    assert await _send_direct(call, inside_pb2.ExecRequest()) is False


async def test_async_concurrent_short_spawns_keep_exit_codes(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)

    async def one() -> bool:
        process = await aclient.machine.spawn(machine.id, ["echo", "hi"])
        await process.resize(80, 24)
        await process.end()
        result = await process.wait()
        return result.ok and result.text == "hi\n" and result.code == 0

    assert all(await asyncio.gather(*(one() for _ in range(24))))
