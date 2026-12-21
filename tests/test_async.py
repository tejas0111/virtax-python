"""The async client against the same fake control plane."""

import pytest

import virtax


@pytest.fixture
async def aclient(cluster):
    connected = virtax.AsyncClient(cluster.endpoint, api_key="test")
    try:
        yield connected
    finally:
        await connected.close()


async def test_async_lifecycle_and_exec(aclient):
    network = await aclient.network.create(name="web")
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(
        boot.id,
        args=["sleep", "infinity"],
        devices=[aclient.machine.device.net("eth0", network.id)],
        wait=True,
    )
    assert machine.phase == "running"
    result = await aclient.machine.exec(machine.id, ["hostname"])
    assert result.ok
    assert result.text.strip() == machine.name

    await aclient.machine.fs.write(machine.id, "/etc/hello", "world\n")
    assert await aclient.machine.fs.read_text(machine.id, "/etc/hello") == "world\n"
    entry = await aclient.machine.fs.stat(machine.id, "/etc/hello")
    assert entry.size == 6

    ranges = await aclient.range.list()
    assert {each.name for each in ranges} == {"public", "web"}
    port = await aclient.port.allocate("public", "tcp", to=(machine.id, "eth0", 80))
    assert port.to == machine.id
    await aclient.port.release(port.id)


async def test_async_capture_and_point_disk(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    point = await aclient.machine.capture(machine.id, name="ready", wait=True)
    assert point.of == machine.id
    copy = await aclient.image.point(point.id)
    fork = await aclient.machine.create(point=point.id, point_disk=copy.id, wait=True)
    assert fork.phase == "running"
    assert fork.id != machine.id
