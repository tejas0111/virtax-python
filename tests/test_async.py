"""The async client against the same fake control plane."""

import asyncio
from contextlib import aclosing

import pytest

import virtax_flow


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
    result = await aclient.machine.exec(machine.id, ["hostname"], terminal=(80, 24))
    assert result.ok
    assert result.text.strip() == machine.name

    await aclient.machine.fs.write(machine.id, "/etc/hello", "world\n")
    assert await aclient.machine.fs.read_text(machine.id, "/etc/hello") == "world\n"
    entry = await aclient.machine.fs.stat(machine.id, "/etc/hello")
    assert entry.size == 6
    await aclient.machine.fs.mkdir(machine.id, "/etc/greeting")
    renamed = await aclient.machine.fs.rename(
        machine.id, "/etc/hello", "/etc/greeting/hello"
    )
    assert renamed.path == b"/etc/greeting/hello"
    assert await aclient.machine.fs.realpath(machine.id, "/etc/greeting/hello") == (
        b"/etc/greeting/hello"
    )
    await aclient.machine.fs.remove(machine.id, "/etc/greeting", recursive=True)

    ranges = await aclient.range.list()
    assert {each.name for each in ranges} == {"public", "web"}
    assert (await aclient.range.get("public")).name == "public"
    port = await aclient.port.allocate("public", "tcp", to=(machine.id, "eth0", 80))
    assert port.to == machine.id
    allowed = await aclient.port.allow(port.id, ["10.0.0.0/8"])
    assert list(getattr(allowed.raw, "from")) == ["10.0.0.0/8"]
    pointed = await aclient.port.point(port.id, to=(machine.id, "eth0", 8080))
    assert pointed.inside == 8080
    await aclient.port.release(port.id)

    connected = await aclient.machine.connect(machine.id, command=["echo", "hi"])
    assert (await connected.wait()).text == "hi\n"


async def test_async_capture_and_point_disk(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    point = await aclient.machine.capture(machine.id, name="ready", wait=True)
    assert point.of == machine.id
    copy = await aclient.image.point(point.id)
    fork = await aclient.machine.create(point=point.id, point_disk=copy.id, wait=True)
    assert fork.phase == "running"
    assert fork.id != machine.id


async def test_async_phase_changes_and_fork(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)

    await aclient.machine.pause(machine.id)
    assert (await aclient.machine.get(machine.id)).phase == "paused"
    await aclient.machine.resume(machine.id)
    assert (await aclient.machine.get(machine.id)).phase == "running"
    await aclient.machine.hibernate(machine.id)
    assert (await aclient.machine.get(machine.id)).phase == "hibernated"
    await aclient.machine.wake(machine.id)
    assert (await aclient.machine.get(machine.id)).phase == "running"

    renamed = await aclient.machine.update(machine.id, name="renamed")
    assert renamed.name == "renamed"
    fork = await aclient.machine.fork(machine.id, name="fork")
    assert fork.phase == "running" and fork.id != machine.id
    kept = []
    held = await aclient.machine.fork(
        machine.id, name="kept-fork", keep_point=True, point_out=kept
    )
    assert len(kept) == 1 and "boot" in kept[0].disks
    assert await aclient.point.get(kept[0].id)
    await aclient.point.remove(kept[0].id)
    await aclient.machine.stop(held.id)
    await aclient.machine.remove(held.id, disks="all")

    watched = []
    async with aclosing(aclient.machine.watch(machine.id, timeout=30)) as changes:
        # Bounded: a missed event fails in 30 s instead of hanging the suite.
        # The bound is generous because a loaded CI box can be slow; a real
        # missed event never arrives, however long the bound is.
        watched.append((await asyncio.wait_for(anext(changes), 30)).phase)
        await aclient.machine.stop(machine.id)
        watched.append((await asyncio.wait_for(anext(changes), 30)).phase)
    assert watched == ["running", "stopped"]


async def test_async_disk_port_cluster(aclient):
    raw = await aclient.disk.from_url("https://example.com/debian.raw", name="raw")
    assert raw.id.startswith("dsk_")
    grown = await aclient.disk.grow(raw.id, 20 * 1024**3)
    assert grown.size == 20 * 1024**3
    renamed = await aclient.disk.update(raw.id, name="renamed")
    assert renamed.name == "renamed"

    network = await aclient.network.create(name="n")
    assert (await aclient.network.get(network.id)).id == network.id

    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(
        boot.id,
        devices=[aclient.machine.device.net("eth0", network.id)],
        wait=True,
    )
    port = await aclient.port.allocate("public", "tcp", to=(machine.id, "eth0", 80))
    assert (await aclient.port.get(port.id)).id == port.id
    assert (await aclient.port.update(port.id, name="renamed")).name == "renamed"
    point = await aclient.machine.capture(machine.id, wait=True)
    assert [each.id for each in await aclient.point.list(of=machine.id)] == [point.id]

    assert (await aclient.cluster.nodes()).members
    assert await aclient.cluster.totals() is not None
    assert await aclient.cluster.pool() is not None
    assert (await aclient.cluster.leader()).leader.name


async def test_async_until_times_out(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        await aclient.machine.until(machine.id, "hibernated", timeout=0.2)
    assert caught.value.code == "timed-out"


async def test_async_watch_honours_its_timeout(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    changes = aclient.machine.watch(machine.id, timeout=0.2)
    try:
        assert (await anext(changes)).phase == "running"
        with pytest.raises(StopAsyncIteration):
            await asyncio.wait_for(anext(changes), 5)
    finally:
        await changes.aclose()


async def test_async_until_reports_a_called_off_start(aclient, cluster):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    await aclient.machine.stop(machine.id)
    cluster.phase_delay = 2.0
    await aclient.machine.start(machine.id)
    await aclient.machine.stop(machine.id)      # calls the start off
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        await aclient.machine.until(machine.id, "running", timeout=5)
    assert caught.value.code == "called-off"
    assert caught.value.failure.fields["doing"] == "start"


async def test_async_until_survives_the_event_stream_ending(aclient, cluster):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    cluster.cut_events_once(0)          # the next event stream ends at once

    async def stop_later():
        await asyncio.sleep(0.2)
        await aclient.machine.stop(machine.id)

    task = asyncio.create_task(stop_later())
    try:
        # The phase is the proof: without a reopen the wait would only spin
        # on Get, and a stream count is racy (handlers start in threads).
        stopped = await aclient.machine.until(machine.id, "stopped", timeout=5)
        assert stopped.phase == "stopped"
    finally:
        await task


async def test_async_watch_survives_the_event_stream_ending(aclient, cluster):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    cluster.cut_events_once(0)

    async def change():
        await asyncio.sleep(0.2)
        await aclient.machine.pause(machine.id)

    task = asyncio.create_task(change())
    seen = []
    async with aclosing(aclient.machine.watch(machine.id)) as changes:
        seen.append((await asyncio.wait_for(anext(changes), 5)).phase)
        seen.append((await asyncio.wait_for(anext(changes), 5)).phase)
    await task
    assert seen == ["running", "paused"]


async def test_async_capture_reports_a_failed_point(aclient, cluster):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    cluster.fail_next_point("no room in the pool")
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        await aclient.machine.capture(machine.id, wait=True)
    assert caught.value.code == "point-failed"


async def test_async_join_converts_rpc_errors(aclient):
    with pytest.raises(virtax_flow.VirtaxError):
        await aclient.machine.join("mch_0000000000000000000", "job")


async def test_async_until_survives_an_aborted_event_stream(aclient, cluster):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    cluster.abort_events_once(0)

    async def stop_later():
        await asyncio.sleep(0.2)
        await aclient.machine.stop(machine.id)

    task = asyncio.create_task(stop_later())
    try:
        stopped = await aclient.machine.until(machine.id, "stopped", timeout=5)
        assert stopped.phase == "stopped"
    finally:
        await task


async def test_async_a_called_off_for_another_phase_does_not_abort(aclient, cluster):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(boot.id, wait=True)
    await aclient.machine.stop(machine.id)
    cluster.phase_delay = 0.3
    await aclient.machine.start(machine.id)
    await aclient.machine.stop(machine.id)          # calls the start off
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        await aclient.machine.until(machine.id, "running", timeout=2)
    assert caught.value.code == "called-off"

    assert (
        await aclient.machine.until(machine.id, "stopped", timeout=5)
    ).phase == "stopped"


async def test_async_list_filters(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    network = await aclient.network.create(name="filtered")
    machine = await aclient.machine.create(
        boot.id,
        devices=[aclient.machine.device.net("eth0", network.id)],
        name="filtered-1",
        wait=True,
    )
    assert [each.id for each in await aclient.machine.list(name="filtered-1")] == [machine.id]
    assert await aclient.machine.list(phase="paused") == []
    assert [each.id for each in await aclient.machine.list(network=network.id)] == [machine.id]
    assert [each.id for each in await aclient.machine.list(disk=boot.id)] == [machine.id]
    assert [each.id for each in await aclient.network.list(name="filtered")] == [network.id]
    assert [each.id for each in await aclient.disk.list(name=boot.name)] == [boot.id]
    point = await aclient.machine.capture(machine.id, name="filtered-point", wait=True)
    assert [each.id for each in await aclient.point.list(of=machine.id)] == [point.id]


async def test_async_create_and_stop_accept_the_sync_options(aclient):
    boot = await aclient.image.oci("docker.io/library/busybox:1.37")
    machine = await aclient.machine.create(
        boot.id,
        name="async-opts",
        cpus=1,
        memory=1024**3,
        args=["sleep", "300"],
        labels={"env": "test"},
        wait=True,
    )
    assert machine.name == "async-opts"
    assert (await aclient.machine.stop(machine.id, grace=5)).wanted == 0
