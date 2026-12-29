import json
import threading
import time

import pytest

from virtax_flow import VirtaxError
from virtax_flow._pb.virtax.cluster import services_pb2
from virtax_flow.bisect import _resume
from virtax_flow.guest_service import GuestServiceCore
from virtax_flow.horizon import rollback_horizon
from virtax_flow.schedules import explore_schedules, replay_schedule


def test_point_topology_survives_seed_removal(client, machine, monkeypatch):
    nets = [client.network.list()[0].id, client.network.create(name="second").id]
    data = client.disk.create(1024**3, wait=True)
    client.machine.plug(machine.id, client.machine.device.net("eth1", nets[1]))
    client.machine.plug(machine.id, client.machine.device.block("data", data.id, mount_at="/data"))
    fs = client.machine.fs
    fs.write(machine.id, "/data/key", "seed")
    point = client.machine.capture(machine.id, wait=True)
    client.machine.stop(machine.id)
    client.machine.remove(machine.id)
    with pytest.raises(VirtaxError) as held:
        client.disk.remove(point.disks["boot"])
    assert held.value.code == "disk-held-by-point"

    create = client.machine.create
    requests = []

    def record_create(**options):
        requests.append(list(options.get("devices", [])))
        return create(**options)

    monkeypatch.setattr(client.machine, "create", record_create)
    a, b = [_resume(client, point, name, 2) for name in ("a", "b")]
    assert len({machine.id, a.id, b.id}) == 3
    for net in nets:
        assert {m.id for m in client.machine.list(network=net)} == {a.id, b.id}
    disks = {data.id}
    for branch, requested in zip((a, b), requests, strict=True):
        devices = branch.raw.shape.devices
        # The fake fills in omitted nets and mounts; verify the actual request too.
        assert list(devices) == requested
        assert branch.phase == "running"
        assert {d.net.name: d.net.network for d in devices if d.HasField("net")} == {
            "eth0": nets[0],
            "eth1": nets[1],
        }
        (block,) = [d.block for d in devices if d.HasField("block")]
        assert (block.name, block.mount_at) == ("data", "/data")
        disks.add(block.disk)
        assert fs.read_text(branch.id, "/data/key") == "seed"
        fs.write(branch.id, "/data/key", branch.id)
    assert len(disks) == 3
    client.point.remove(point.id)
    assert point.disks["boot"] not in {disk.id for disk in client.disk.list()}
    for branch in (a, b):
        assert fs.read_text(branch.id, "/data/key") == branch.id


def test_device_overrides_do_not_change_point(client, machine):
    data = client.disk.create(1024**3, wait=True)
    client.machine.plug(machine.id, client.machine.device.block("data", data.id, mount_at="/data"))
    point = client.machine.capture(machine.id, wait=True)
    client.machine.unplug(machine.id, "eth0")
    client.machine.unplug(machine.id, "data")
    isolated = client.network.create(name="isolated")
    copy = client.disk.copy(data.id)
    branch = client.machine.create(
        point=point.id,
        devices=[
            client.machine.device.net("eth0", isolated.id),
            client.machine.device.block("data", copy.id, mount_at="/override"),
        ],
        wait=True,
    )
    assert len(branch.raw.shape.devices) == 2
    assert [m.id for m in client.machine.list(network=isolated.id)] == [branch.id]
    (block,) = [d.block for d in branch.raw.shape.devices if d.HasField("block")]
    assert (block.disk, block.mount_at) == (copy.id, "/override")
    assert client.point.get(point.id).raw.shape == point.raw.shape


@pytest.mark.parametrize("action", ["stop", "hibernate", "remove"])
def test_pending_failure_is_terminal_even_after_restart(client, cluster, machine, action):
    ready = client.machine.capture(machine.id, wait=True)
    cluster.ready_delay = 30
    pending = client.machine.capture(machine.id)
    with pytest.raises(VirtaxError) as error:
        client.disk.copy(pending.disks["boot"])
    assert error.value.code == "not-ready"
    if action == "hibernate":
        client.machine.hibernate(machine.id)
        client.machine.wake(machine.id)
    else:
        client.machine.stop(machine.id)
        if action == "remove":
            client.machine.remove(machine.id)
        else:
            client.machine.start(machine.id)
    cluster._point_ready(pending.id)  # simulate the delayed callback after source loss
    result = client.point.get(pending.id)
    assert result.failed and not result.ready
    assert [e.point_failed.point for e in cluster._events if e.HasField("point_failed")] == [
        pending.id
    ]
    assert client.point.get(ready.id).ready


@pytest.mark.parametrize("sleep, wake", [("stop", "start"), ("hibernate", "wake")])
def test_placement_reselected(client, machine, sleep, wake):
    getattr(client.machine, sleep)(machine.id)
    assert client.machine.get(machine.id).on is None
    client.cluster.exclude(machine.on)
    getattr(client.machine, wake)(machine.id)
    assert client.machine.get(machine.id).on == "worker-2"


def test_removal_fails_pending_capture_of_sleeping_guest(client, cluster, machine):
    client.machine.hibernate(machine.id)
    cluster.ready_delay = 30
    point = client.machine.capture(machine.id)
    assert not point.ready
    client.machine.remove(machine.id)
    cluster._point_ready(point.id)
    assert client.point.get(point.id).failed


def test_capture_shares_one_deadline_across_slow_services(client, cluster, monkeypatch):
    assert (cluster.hook_service_timeout, cluster.hook_total_timeout) == (5, 10)
    cluster.hook_service_timeout = 0.1
    cluster.hook_total_timeout = 0.2
    names = ["first", "second", "third"]
    for name in names:
        cluster.define_guest_service(name, hooks=[services_pb2.HOOK_BEFORE_CAPTURE])
        cluster.register_guest_service(name, GuestServiceCore(name))
    seed = client.machine.create(client.image.oci("busybox").id, services=[(n, {}) for n in names])
    release = threading.Event()
    started = []

    def slow_hook(self, moment):
        started.append(moment)
        return release.wait(40)

    monkeypatch.setattr(GuestServiceCore, "hook", slow_hook)
    began = time.monotonic()
    try:
        client.machine.capture(seed.id)
    finally:
        release.set()
    assert time.monotonic() - began < 20.0
    assert len(started) == 2
    assert [(e["service"], e["ok"], e["error"]) for e in cluster.guest_hook_log] == [
        (name, False, "timeout") for name in names
    ]


def test_sleeping_capture_does_not_call_guest(client, cluster):
    cluster.define_guest_service(
        "probe",
        hooks=[
            services_pb2.HOOK_BEFORE_CAPTURE,
            services_pb2.HOOK_AFTER_WAKE,
            services_pb2.HOOK_AFTER_START_FROM_POINT,
        ],
    )
    cluster.register_guest_service("probe", GuestServiceCore("probe"))
    seed = client.machine.create(client.image.oci("busybox").id, services=[("probe", {})])
    client.machine.hibernate(seed.id)
    cluster.ready_delay = 0.05
    point = client.machine.capture(seed.id, wait=True, timeout=2)
    assert client.machine.get(seed.id).phase == "hibernated"
    fork = _resume(client, point, "child", 2)
    client.machine.wake(seed.id)

    def moments(machine):
        log = json.loads(client.machine.call(machine.id, "probe", "/virtax.flow.State/Hooks"))
        return [entry["moment"] for entry in log["audit"]]

    assert moments(seed) == ["before-capture", "after-wake"]
    assert moments(fork) == ["after-start-from-point"]


@pytest.mark.parametrize("engine", ["explore", "replay", "horizon"])
def test_borrowed_root_waits_strictly_and_survives(client, cluster, machine, engine):
    actors = {name: [{"id": name, "write": ["/key", name]}] for name in ("A", "B")}
    reader = {"fs_exists": "/key"}
    client.machine.fs.write(machine.id, "/key", "initial")

    def run(source, timeout):
        if engine == "explore":
            return explore_schedules(client, actors, reader, from_=source, timeout=timeout)
        if engine == "replay":
            return replay_schedule(
                client, actors, reader, ["A", "B"], from_=source, timeout=timeout
            )
        return rollback_horizon(
            client,
            [{"id": "one", "do": [{"write": ["/key", "one"]}]}],
            new_reader=reader,
            old_reader=reader,
            from_=source,
            timeout=timeout,
        )

    cluster.ready_delay = 30
    point = client.machine.capture(machine.id)
    with pytest.raises(VirtaxError) as timed_out:
        run(point.id, 0.05)
    assert "deadline" in str(timed_out.value).lower()
    assert not client.point.get(point.id).ready
    cluster.ready_delay = 0
    cluster._point_ready(point.id)
    report = run(point.id, 2)
    assert report.status in {"all-pass", "pass", "safe"} and report.cleanup_ok
    assert [p.id for p in client.point.list()] == [point.id]
    if engine == "horizon":
        assert not report.warnings
        assert "before-capture" in run(machine.id, 2).as_dict()["warnings"][0]
    cluster.fail_next_point("lost source")
    failed = client.machine.capture(machine.id)
    with pytest.raises(VirtaxError) as failure:
        run(failed.id, 2)
    assert failure.value.code == "point-failed"
    assert client.point.get(failed.id).failed == "lost source"
    client.point.remove(failed.id)
    with pytest.raises(VirtaxError) as missing:
        run(failed.id, 2)
    assert missing.value.code == "no-such-point"
