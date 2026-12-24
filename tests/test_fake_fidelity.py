"""The five defects an independent reviewer found in the fake."""

import threading
import time

import pytest

import virtax
from virtax.testing import Control


def test_an_open_event_stream_does_not_block_other_calls(client, machine):
    stream = client.cluster.events(machine=machine.id, after=0, follow=True)
    next(stream)                     # the stream is left open, mid-iteration
    answered = {}

    def ask():
        answered["machine"] = client.machine.get(machine.id)

    thread = threading.Thread(target=ask)
    thread.start()
    try:
        thread.join(2)
        assert not thread.is_alive(), "an open event stream blocked another call"
        assert answered["machine"].id == machine.id
    finally:
        stream.close()


def test_a_failed_disk_never_becomes_ready(client, cluster):
    cluster.ready_delay = 0.1
    cluster.fail_next_disk("the image is not there")
    with pytest.raises(virtax.VirtaxError):
        client.image.oci("docker.io/library/nope:1")
    time.sleep(0.25)                  # past the delay: it must still not be ready
    disk = client.disk.list()[0]
    assert not disk.ready
    assert disk.failed == "the image is not there"


def test_machine_list_filters(client):
    net = client.network.create(name="tenant")
    with_net = client.machine.create(
        client.image.oci("busybox").id,
        devices=[client.machine.device.net("eth0", net.id)],
        name="a",
        wait=True,
    )
    plain = client.machine.create(client.image.oci("busybox").id, name="b", wait=True)
    client.machine.update(with_net.id, labels={"team": "x"}, tags=["prod"])

    assert [each.id for each in client.machine.list(network=net.id)] == [with_net.id]
    assert [each.id for each in client.machine.list(labels={"team": "x"})] == [with_net.id]
    assert [each.id for each in client.machine.list(tags=["prod"])] == [with_net.id]
    boot = client.machine.capture(with_net.id, wait=True).disks["boot"]
    assert [each.id for each in client.machine.list(disk=boot)] == [with_net.id]
    assert plain.id not in [each.id for each in client.machine.list(network=net.id)]


def test_a_failed_plug_leaves_no_phantom(client):
    net = client.network.create(name="tenant")
    with pytest.raises(virtax.VirtaxError):
        client.machine.plug(
            "mch_0000000000000000000", client.machine.device.net("eth0", net.id)
        )
    client.network.remove(net.id)     # nothing holds it


def test_a_point_freezes_its_disk(client, machine):
    point = client.machine.capture(machine.id, wait=True)
    boot = point.disks["boot"]
    assert client.disk.get(boot).frozen
    assert [each.id for each in client.disk.list(frozen=True)] == [boot]

    client.point.remove(point.id)
    assert not client.disk.get(boot).frozen


def test_a_bad_key_is_refused():
    with Control(api_key="good") as cluster:
        bad = virtax.connect(cluster.endpoint, api_key="bad")
        try:
            with pytest.raises(virtax.ForbiddenError):
                bad.cluster.version()
        finally:
            bad.close()
        good = virtax.connect(cluster.endpoint, api_key="good")
        try:
            assert good.cluster.version().build == "virtax-fake"
        finally:
            good.close()


def test_an_open_log_stream_does_not_block_other_calls(client, machine):
    client.machine.exec(machine.id, ["echo", "one"])
    stream = client.machine.logs(machine.id, follow=True)
    next(stream)                       # left open, mid-iteration
    answered = {}

    def ask():
        answered["machine"] = client.machine.get(machine.id)

    thread = threading.Thread(target=ask)
    thread.start()
    try:
        thread.join(2)
        assert not thread.is_alive(), "an open log stream blocked another call"
    finally:
        stream.close()


def test_gateway_ports_do_not_collide(client):
    first = client.gateway.create("public")
    second = client.gateway.create("public")
    assert first.port != second.port
    client.gateway.remove(first.id)
    third = client.gateway.create("public")
    assert third.port not in {second.port}
    asked = client.gateway.create("public", port=5000)
    assert asked.port == 5000


def test_port_allocation_respects_the_range(client):
    with pytest.raises(virtax.VirtaxError) as caught:
        client.port.allocate("web", "tcp")          # a hosts range
    assert caught.value.code == "not-for-ports"

    with pytest.raises(virtax.VirtaxError):
        client.port.allocate("public", "tcp", port=(1, 1))   # never given out

    top = client.port.allocate("public", "tcp", port=65535)
    assert top.port == 65535
    following = client.port.allocate("public", "tcp")
    assert 2000 <= following.port <= 65535


def test_removing_a_machine_clears_what_pointed_at_it(client):
    network = client.network.create(name="n")
    machine = client.machine.create(
        client.image.oci("busybox").id,
        devices=[client.machine.device.net("eth0", network.id)],
        wait=True,
    )
    port = client.port.allocate("public", "tcp", to=(machine.id, "eth0", 80))
    host = client.host.create("x.example.com", to=(machine.id, 80))
    gateway = client.gateway.create("public", to=machine.id)

    client.machine.stop(machine.id)
    client.machine.remove(machine.id)

    assert not client.port.get(port.id).raw.HasField("to")
    assert not client.host.get(host.id).HasField("to")
    assert not client.gateway.get(gateway.id).HasField("to")


def test_list_filters_are_honoured(client, machine):
    client.port.allocate("public", "tcp", to=(machine.id, "eth0", 80), name="one")
    client.port.allocate("public", "tcp", to=(machine.id, "eth0", 80), name="two")
    assert [each.name for each in client.port.list(name="one")] == ["one"]

    gateway = client.gateway.create("public", name="gw")
    assert client.gateway.list(range="web") == []
    assert [each.id for each in client.gateway.list(range="public")] == [gateway.id]
    assert [each.id for each in client.gateway.list(name="gw")] == [gateway.id]

    issued = client.certificate.issue(["app.example.com"], "default")
    client.certificate.issue(["other.example.com"], "default")
    assert [each.id for each in client.certificate.list(covering="app.example.com")] == [
        issued.id
    ]

    host = client.host.create("x.example.com", to=(machine.id, 80))
    assert [each.id for each in client.host.list(certificate=host.certificate)] == [host.id]

