"""Run virtax_flow workflows on the official `virtax` SDK client.

Both packages are installed side by side; this test proves the workflow layer
does not need to replace the sponsor's client.
"""

from __future__ import annotations

import pytest

import virtax_flow
from virtax_flow.testing import Control, StatefulGuest, migration_scenario

virtax = pytest.importorskip("virtax")


@pytest.fixture
def official_cluster():
    guest = StatefulGuest()
    with Control(exec_handler=guest.handler) as cluster:
        guest.bind(cluster)
        # The official SDK's dialer is patched only for this in-process test,
        # exactly as scripts/differential.py does against the same fake.
        from virtax._dial import dialing

        original = dialing.port
        dialing.port = int(cluster.endpoint.rsplit(":", 1)[1])
        try:
            with virtax.Client("127.0.0.1", proof="test") as official:
                yield virtax_flow.adapt(official), guest
        finally:
            dialing.port = original


def test_bisect_runs_on_the_official_sdk(official_cluster):
    from virtax_flow.bisect import bisect as run_bisect

    adapter, _guest = official_cluster
    boot = adapter.image.oci("docker.io/library/busybox:1.37")
    base = adapter.machine.create(boot.id, name="official-base", wait=True)
    scenario = migration_scenario(8, 6)
    result = run_bisect(
        adapter, scenario["steps"], scenario["check"], from_=base.id
    )
    assert result.reproduced is True
    assert result.first_bad == 6
    assert result.confirmed is True
    assert result.culprit == ["migrate", "6", "bad"]


def test_explore_and_lineage_run_on_the_official_sdk(official_cluster):
    adapter, _guest = official_cluster
    boot = adapter.image.oci("docker.io/library/busybox:1.37")
    base = adapter.machine.create(boot.id, name="official-explore", wait=True)
    with virtax_flow.explore(adapter, base.id, {
        "a": ["hostname"], "b": ["fail"],
    }) as run:
        assert [each.ok for each in run.outcomes] == [True, False]
        assert run.best() is not None and run.best().plan == "a"
    graph = virtax_flow.Lineage.from_client(adapter)
    assert base.id in graph.nodes
    assert graph.events > 0


def test_compare_runs_on_the_official_sdk(official_cluster):
    adapter, _guest = official_cluster
    boot = adapter.image.oci("docker.io/library/busybox:1.37")
    base = adapter.machine.create(boot.id, name="official-compare", wait=True)
    with adapter.machine.branches(
        base.id, count=2, name="cmp"
    ) as (left, right):
        adapter._official.fs.write(left.id, "/state", b"ok\n")
        adapter._official.fs.write(right.id, "/state", b"BAD\n")
        seen = virtax_flow.compare(adapter, left.id, right.id)
        assert seen.changed == ("/state",)


def test_canary_runs_on_the_official_sdk(official_cluster):
    adapter, _guest = official_cluster
    import virtax

    net = adapter._official.network.create(name="official-canary")
    boot = adapter.image.oci("docker.io/library/busybox:1.37")
    prod = adapter.machine.create(
        boot.id, name="prod",
        devices=[virtax.NetDevice(name="eth0", network=net.id)],
        wait=True,
    )
    port = adapter.port.allocate("public", "tcp", to=(prod.id, "eth0", 8080))
    with virtax_flow.canary(
        adapter, prod.id, {"a": ["hostname"], "b": ["fail"]},
        port=port.id, probe=lambda url: True,
    ) as promotion:
        assert promotion.branch.id != prod.id
        assert adapter.port.get(port.id).to == promotion.branch.id
        promotion.commit()
    assert adapter.port.get(port.id).to == promotion.branch.id


def test_race_runs_on_the_official_sdk(official_cluster):
    adapter, _guest = official_cluster
    boot = adapter.image.oci("docker.io/library/busybox:1.37")
    base = adapter.machine.create(boot.id, name="official-race", wait=True)
    winner = virtax_flow.race(
        adapter, base.id, {"a": ["hostname"], "b": ["fail"]}, plan_timeout=10.0
    )
    assert winner is not None and winner.ok and winner.plan == "a"


def test_compat_enforces_deadlines_without_unsupported_warnings(
    official_cluster, caplog
):
    import logging
    import time

    from virtax_flow.compat import _with_deadline

    adapter, _guest = official_cluster
    with caplog.at_level(logging.WARNING, logger="virtax_flow.compat"):
        boot = adapter.image.oci("docker.io/library/busybox:1.37", timeout=60)
        adapter.machine.create(boot.id, name="deadline-test", timeout=60, wait=True)
        events = list(adapter.cluster.events(after=0, resume=True, timeout=5))
    messages = "\n".join(record.message for record in caplog.records)
    assert events
    assert "official cluster.events ignores" not in messages
    assert "official image.oci ignores timeout=" not in messages
    assert "official machine.create ignores timeout=" not in messages

    def slow():
        time.sleep(30.0)
        return "late"

    began = time.monotonic()
    with pytest.raises(virtax_flow.VirtaxError) as caught:
        _with_deadline(slow, 0.02, "slow-call")
    assert caught.value.code == "timed-out"
    assert time.monotonic() - began < 15.0


def test_compat_events_timeout_raises_a_typed_error(official_cluster, monkeypatch):
    import threading

    import pytest

    from virtax_flow.errors import VirtaxError

    adapter, _guest = official_cluster
    stop = threading.Event()

    def never_ends(**kwargs):
        stop.wait(30)
        return iter(())

    monkeypatch.setattr(adapter._official.cluster, "events", never_ends)
    try:
        with pytest.raises(VirtaxError) as caught:
            list(adapter.cluster.events(after=0, timeout=0.15))
        assert caught.value.code == "timed-out"
    finally:
        stop.set()


def test_official_adapter_keeps_point_while_a_winner_runs(official_cluster):
    from contextlib import suppress

    adapter, _guest = official_cluster
    boot = adapter.image.oci("docker.io/library/busybox:1.37")
    base = adapter.machine.create(boot.id, name="keep-point-base", wait=True)
    kept: set[str] = set()
    with adapter.machine.branches(base.id, count=2, keep=kept) as made:
        kept.add(made[0].id)
        points = list(adapter._official.point.list(of=base.id))
        assert len(points) == 1
    assert len(list(adapter._official.point.list(of=base.id))) == 1
    with suppress(Exception):
        adapter._official.machine.stop(made[0].id)
        adapter._official.machine.remove(made[0].id, disks="all")
    adapter.point.remove(str(points[0].id))


def test_compat_events_timeout_closes_streams_and_threads(official_cluster, monkeypatch):
    import threading
    import time

    from virtax_flow.errors import VirtaxError

    adapter, _guest = official_cluster
    closed: list[int] = []

    class Stream:
        def __init__(self):
            self.done = threading.Event()
            self.uid = len(closed) + 1

        def __iter__(self):
            self.done.wait(30)
            return iter(())

        def close(self):
            closed.append(self.uid)
            self.done.set()

    monkeypatch.setattr(adapter._official.cluster, "events", lambda **kw: Stream())
    before = set(threading.enumerate())
    for _ in range(3):
        with pytest.raises(VirtaxError) as caught:
            list(adapter.cluster.events(after=0, follow=True, timeout=0.03))
        assert caught.value.code == "timed-out"
    deadline = time.monotonic() + 2.0
    while (set(threading.enumerate()) - before) and time.monotonic() < deadline:
        time.sleep(0.01)
    assert not (set(threading.enumerate()) - before)
    assert len(set(closed)) == 3


def test_compat_strict_readiness_raises_typed_failures(official_cluster, monkeypatch):
    import dataclasses

    from virtax_flow.errors import VirtaxError

    adapter, _guest = official_cluster
    official = adapter._official
    disk_ready, point_ready = official.disk.ready, official.point.ready
    monkeypatch.setattr(
        official.disk, "ready",
        lambda ref: dataclasses.replace(disk_ready(ref), failed="cannot fetch"),
    )
    monkeypatch.setattr(
        official.point, "ready",
        lambda ref: dataclasses.replace(point_ready(ref), failed="no room in the pool"),
    )
    boot = adapter.image.oci("docker.io/library/busybox:1.37")
    base = adapter.machine.create(boot.id, name="strict-point", wait=True)
    with pytest.raises(VirtaxError) as disk_error:
        adapter.disk.ready(boot.id, strict=True)
    assert disk_error.value.code == "disk-failed"
    assert "cannot fetch" in str(disk_error.value)
    point = adapter.machine.capture(base.id)
    with pytest.raises(VirtaxError) as point_error:
        adapter.point.ready(str(point.id), strict=True)
    assert point_error.value.code == "point-failed"
    assert "no room in the pool" in str(point_error.value)


def test_official_adapter_branches_hold_their_point_until_teardown():
    guest = StatefulGuest()
    with Control(exec_handler=guest.handler) as cluster:
        guest.bind(cluster)
        from virtax._dial import dialing

        original = dialing.port
        dialing.port = int(cluster.endpoint.rsplit(":", 1)[1])
        try:
            with virtax.Client("127.0.0.1", proof="test") as official:
                adapter = virtax_flow.adapt(official)
                boot = adapter.image.oci("docker.io/library/busybox:1.37")
                base = adapter.machine.create(boot.id, name="adapter-base", wait=True)
                with adapter.machine.branches(base.id, count=2) as made:
                    assert len(made) == 2
                    assert len(cluster._points) == 1
                assert not cluster._points
        finally:
            dialing.port = original
